#!/usr/bin/env python3
"""Standalone Local Web Server for Taiwan Key Price Lab (PL-03 Prototype).

Zero external pip dependencies. Completely isolated from Investor Twin (port 8765).
Binds 0.0.0.0:8777 by default so it is accessible locally AND over Tailscale.

Endpoints:
  GET  /                       -> web/index.html
  GET  /style.css, /app.js     -> static assets under web/
  GET  /api/health             -> liveness check
  GET  /api/search?q=...       -> TWSE + TPEx ticker / Chinese name autocomplete
  GET  /api/analyze?q=...&window=1y|6m&refresh=0|1 -> full 6-dimension key price analysis
  GET  /api/notes?ticker=...   -> local personal observation notes (gitignored)
  POST /api/notes              -> save / delete personal observation note
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LAB_ROOT = os.path.dirname(os.path.abspath(__file__))
if LAB_ROOT not in sys.path:
    sys.path.insert(0, LAB_ROOT)

from data_fetcher import fetch_stock_ohlcv
from key_price_engine import analyze_key_prices
from tw_stock_catalog import search_stocks

WEB_DIR = os.path.join(LAB_ROOT, "web")
NOTES_DIR = os.path.join(LAB_ROOT, "_notes")
NOTES_PATH = os.path.join(NOTES_DIR, "observations.json")
TAIPEI_TZ = datetime.timezone(datetime.timedelta(hours=8))


def _load_notes_store() -> dict:
    if not os.path.isfile(NOTES_PATH):
        return {"notes": {}, "recent": []}
    try:
        with open(NOTES_PATH, encoding="utf-8-sig") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            data.setdefault("notes", {})
            data.setdefault("recent", [])
            return data
    except Exception:
        pass
    return {"notes": {}, "recent": []}


def _save_notes_store(store: dict) -> None:
    os.makedirs(NOTES_DIR, exist_ok=True)
    with open(NOTES_PATH, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(store, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def _record_recent(stock: dict) -> None:
    try:
        store = _load_notes_store()
        tk = str(stock.get("ticker") or "").strip().upper()
        if not tk:
            return
        recent = [r for r in (store.get("recent") or []) if isinstance(r, dict) and r.get("ticker") != tk]
        recent.insert(0, {
            "ticker": tk,
            "name": stock.get("name") or tk,
            "market": stock.get("market") or "TWSE",
        })
        store["recent"] = recent[:10]
        _save_notes_store(store)
    except Exception:
        pass


class KeyPriceHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write(f"[KeyPriceLab] {self.address_string()} - {fmt % args}\n")

    def _send_json(self, payload: dict, status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_static(self, filename: str, content_type: str) -> None:
        full = os.path.join(WEB_DIR, filename)
        if not os.path.isfile(full):
            self._send_json({"ok": False, "error": "not_found"}, 404)
            return
        with open(full, "rb") as fh:
            raw = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            return self._send_static("index.html", "text/html; charset=utf-8")
        if path == "/style.css":
            return self._send_static("style.css", "text/css; charset=utf-8")
        if path == "/app.js":
            return self._send_static("app.js", "application/javascript; charset=utf-8")

        if path == "/api/health":
            return self._send_json({
                "ok": True,
                "app": "Key Price Lab (PL-03 Standalone Prototype)",
                "isolatedFromInvestorTwin": True,
            })

        if path == "/api/search":
            q = (qs.get("q") or [""])[0]
            try:
                items = search_stocks(q, limit=12)
                return self._send_json({"ok": True, "items": items})
            except Exception as exc:
                return self._send_json({"ok": False, "error": str(exc)}, 500)

        if path == "/api/recent":
            store = _load_notes_store()
            recent = []
            for item in (store.get("recent") or []):
                if not isinstance(item, dict):
                    continue
                tk = str(item.get("ticker") or "").strip().upper()
                nm = str(item.get("name") or tk).strip()
                if tk and nm == tk:
                    try:
                        matched = search_stocks(tk, limit=1)
                        if matched and matched[0]["ticker"] == tk:
                            nm = matched[0]["name"]
                    except Exception:
                        pass
                recent.append({
                    "ticker": tk,
                    "name": nm,
                    "market": item.get("market") or "TWSE",
                })
            return self._send_json({"ok": True, "recent": recent})

        if path == "/api/notes":
            tk = str((qs.get("ticker") or [""])[0]).strip().upper()
            store = _load_notes_store()
            notes = (store.get("notes") or {}).get(tk, []) if tk else []
            return self._send_json({"ok": True, "ticker": tk, "notes": notes})

        if path == "/api/analyze":
            q = str((qs.get("q") or [""])[0]).strip()
            window = str((qs.get("window") or ["1y"])[0]).strip().lower()
            refresh = str((qs.get("refresh") or ["0"])[0]).strip().lower() in ("1", "true", "yes")
            if not q:
                return self._send_json({"ok": False, "error": "missing_query", "message": "請輸入台股股號或公司簡稱（例如：2330、台積電、3324、雙鴻）"}, 400)
            try:
                fetched = fetch_stock_ohlcv(q, force_refresh=refresh)
                analysis = analyze_key_prices(
                    bars_full=fetched["bars"],
                    stock_info=fetched["stock"],
                    window=window,
                    source_meta={
                        "sourceLabel": fetched.get("sourceLabel"),
                        "priceAdjusted": fetched.get("priceAdjusted"),
                        "fetchedAt": fetched.get("fetchedAt"),
                        "fromCache": fetched.get("fromCache"),
                    },
                )
                _record_recent(fetched["stock"])
                return self._send_json({"ok": True, "analysis": analysis})
            except ValueError as exc:
                return self._send_json({"ok": False, "error": "invalid_stock", "message": str(exc)}, 400)
            except Exception as exc:
                return self._send_json({"ok": False, "error": "fetch_or_compute_error", "message": str(exc)}, 502)

        return self._send_json({"ok": False, "error": "not_found"}, 404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/api/notes":
            return self._send_json({"ok": False, "error": "not_found"}, 404)

        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length).decode("utf-8", errors="replace") if length > 0 else "{}"
            body = json.loads(raw)
        except Exception:
            return self._send_json({"ok": False, "error": "invalid_json"}, 400)

        ticker = re.sub(r"[^0-9A-Z]", "", str(body.get("ticker") or "").upper())
        action = str(body.get("action") or "add").strip().lower()
        if not ticker:
            return self._send_json({"ok": False, "error": "missing_ticker", "message": "缺少標的代號"}, 400)

        store = _load_notes_store()
        notes_map = store.setdefault("notes", {})
        cur_list = list(notes_map.get(ticker) or [])

        if action == "delete":
            nid = str(body.get("id") or "").strip()
            cur_list = [n for n in cur_list if str(n.get("id")) != nid]
        else:
            text = str(body.get("text") or "").strip()
            if not text:
                return self._send_json({"ok": False, "error": "empty_note", "message": "觀察筆記內容不可為空白"}, 400)
            now = datetime.datetime.now(TAIPEI_TZ)
            cur_list.insert(0, {
                "id": now.strftime("%Y%m%d%H%M%S%f"),
                "date": now.strftime("%Y-%m-%d %H:%M"),
                "window": str(body.get("window") or "1y"),
                "priceAtNote": body.get("priceAtNote"),
                "text": text,
            })

        notes_map[ticker] = cur_list[:50]
        _save_notes_store(store)
        return self._send_json({"ok": True, "ticker": ticker, "notes": notes_map[ticker]})


def main() -> int:
    parser = argparse.ArgumentParser(description="Standalone Taiwan Key Price Lab Server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8777)
    args = parser.parse_args()

    srv = ThreadingHTTPServer((args.host, args.port), KeyPriceHandler)
    print(f"Key Price Lab running at http://localhost:{args.port}/ (bound {args.host}:{args.port})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
