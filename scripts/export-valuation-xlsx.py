#!/usr/bin/env python3
"""Investor Twin — Zero-Dependency Dynamic-Formula .xlsx Valuation Exporter (D-009).

Generates an institutional-style OOXML (.xlsx) workbook using Python standard library
(`zipfile` + XML) only — no openpyxl/xlsxwriter dependency required.

Conventions (adapted from Anthropic Model Builder):
  - Blue font (style 2)  : Hardcoded / external inputs & assumptions
  - Black font (style 3) : Dynamic Excel formulas (e.g., =B4*B5, =B6*(1-B7))
  - Bold header (style 1): Section / table headers with light slate fill
  - Highlight (style 4)  : Warning / audit flags

Sheets:
  1. Summary & Valuation  (Dynamic formulas for Historical PE, Forward PE, PB/ROE, DCF, Margin of Safety)
  2. Financial Quality    (Dynamic FCF = OCF - CapEx, OCF/NI, FCF/NI)
  3. Sensitivity          (Dynamic 2D EPS x P/E table using Excel cell references)
  4. Model Audit          (Independent 10-rule audit report & findings)
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
import zipfile


def col_letter(idx_1based: int) -> str:
    out = ""
    n = idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out


def cell_ref(row: int, col: int) -> str:
    return f"{col_letter(col)}{row}"


def xml_escape(text: str) -> str:
    return html.escape(str(text), quote=False)


class SheetBuilder:
    def __init__(self, name: str):
        self.name = name[:31]
        self.rows: dict[int, dict[int, dict]] = {}

    def set_str(self, row: int, col: int, val: str, style: int = 0) -> None:
        self.rows.setdefault(row, {})[col] = {"type": "str", "val": str(val), "style": style}

    def set_num(self, row: int, col: int, val: float | int | None, style: int = 2) -> None:
        if val is None:
            self.set_str(row, col, "[UNSOURCED]", style=4)
            return
        self.rows.setdefault(row, {})[col] = {"type": "num", "val": float(val), "style": style}

    def set_formula(self, row: int, col: int, formula: str, cached: float | int | None = None, style: int = 3) -> None:
        f_clean = formula.lstrip("=")
        self.rows.setdefault(row, {})[col] = {"type": "formula", "formula": f_clean, "cached": cached, "style": style}

    def to_xml(self) -> str:
        lines = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
            "<cols>",
            '<col min="1" max="1" width="32" customWidth="1"/>',
            '<col min="2" max="8" width="18" customWidth="1"/>',
            "</cols>",
            "<sheetData>",
        ]
        for r_idx in sorted(self.rows.keys()):
            lines.append(f'<row r="{r_idx}">')
            for c_idx in sorted(self.rows[r_idx].keys()):
                cell = self.rows[r_idx][c_idx]
                ref = cell_ref(r_idx, c_idx)
                st = cell.get("style", 0)
                ctype = cell["type"]
                if ctype == "str":
                    lines.append(f'<c r="{ref}" t="inlineStr" s="{st}"><is><t>{xml_escape(cell["val"])}</t></is></c>')
                elif ctype == "num":
                    lines.append(f'<c r="{ref}" s="{st}"><v>{cell["val"]}</v></c>')
                elif ctype == "formula":
                    v_tag = f'<v>{cell["cached"]}</v>' if cell.get("cached") is not None else ""
                    lines.append(f'<c r="{ref}" s="{st}"><f>{xml_escape(cell["formula"])}</f>{v_tag}</c>')
            lines.append("</row>")
        lines.append("</sheetData></worksheet>")
        return "".join(lines)


STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="2">
    <numFmt numFmtId="164" formatCode="#,##0.00"/>
    <numFmt numFmtId="165" formatCode="0.0%"/>
  </numFmts>
  <fonts count="5">
    <font><sz val="11"/><color rgb="FF1E293B"/><name val="Calibri"/></font>
    <font><b/><sz val="11"/><color rgb="FF0F172A"/><name val="Calibri"/></font>
    <font><sz val="11"/><color rgb="FF0000FF"/><name val="Calibri"/></font>
    <font><b/><sz val="11"/><color rgb="FF000000"/><name val="Calibri"/></font>
    <font><b/><sz val="11"/><color rgb="FF92400E"/><name val="Calibri"/></font>
  </fonts>
  <fills count="4">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFE2E8F0"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFEF3C7"/><bgColor indexed="64"/></patternFill></fill>
  </fills>
  <borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="7">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>
    <xf numFmtId="164" fontId="2" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/>
    <xf numFmtId="164" fontId="3" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/>
    <xf numFmtId="0" fontId="4" fillId="3" borderId="0" xfId="0" applyFont="1" applyFill="1"/>
    <xf numFmtId="165" fontId="2" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/>
    <xf numFmtId="165" fontId="3" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/>
  </cellXfs>
</styleSheet>
"""


def get_val(mi: dict, method: str, field: str):
    node = (mi or {}).get(method, {}).get(field)
    if isinstance(node, dict):
        return node.get("value")
    return node


def build_workbook_from_output(output_data: dict, out_path: str) -> str:
    case = output_data.get("case") or {}
    company = case.get("company") or {}
    profile = case.get("valuationProfile") or {}
    val = case.get("valuation") or {}
    mi = val.get("methodInputs") or {}
    fvs = val.get("methodFairValues") or {}
    as_of = output_data.get("asOf") or case.get("origin", {}).get("updatedAt") or ""

    # Sheet 1: Summary & Valuation
    s1 = SheetBuilder("Summary & Valuation")
    s1.set_str(1, 1, f"Investor Twin Valuation Model — {case.get('title') or case.get('id')}", style=1)
    s1.set_str(1, 2, f"asOf: {as_of}", style=1)
    s1.set_str(1, 3, "Blue=Input/Assumption | Black=Dynamic Formula | Impact != Recommendation", style=4)

    s1.set_str(3, 1, "Company / Ticker", style=1)
    s1.set_str(3, 2, f"{company.get('name', '')} ({company.get('ticker', '')})", style=0)
    s1.set_str(3, 3, "Currency", style=1)
    s1.set_str(3, 4, str(company.get("currency") or "TWD"), style=0)

    s1.set_str(4, 1, "Primary / Secondary / Cross", style=1)
    s1.set_str(4, 2, f"{profile.get('primaryMethod') or '--'} / {profile.get('secondaryMethod') or '--'} / {profile.get('crossCheckMethod') or '--'}", style=0)
    s1.set_str(5, 1, "Current Price [FACT]", style=1)
    s1.set_num(5, 2, val.get("currentPrice"), style=2)
    s1.set_str(6, 1, "Margin of Safety [ASSUMPTION]", style=1)
    s1.set_num(6, 2, val.get("marginOfSafety"), style=5)

    # Historical PE block (rows 8-12)
    s1.set_str(8, 1, "Method 1: Historical PE (P/E River)", style=1)
    for col, hdr in enumerate(["Input / Metric", "Bear", "Base", "Bull", "20% MoS Reference"], start=1):
        s1.set_str(9, col, hdr, style=1)
    s1.set_str(10, 1, "Reference EPS [FACT]", style=0)
    ref_eps = get_val(mi, "Historical PE", "referenceEPS")
    s1.set_num(10, 2, ref_eps, style=2)
    s1.set_str(11, 1, "Historical P/E Multiple [ASSUMPTION]", style=0)
    s1.set_num(11, 2, get_val(mi, "Historical PE", "historicalPEBear"), style=2)
    s1.set_num(11, 3, get_val(mi, "Historical PE", "historicalPEBase"), style=2)
    s1.set_num(11, 4, get_val(mi, "Historical PE", "historicalPEBull"), style=2)
    s1.set_str(12, 1, "Implied Valuation Range (Formula)", style=1)
    h_fv = fvs.get("Historical PE") or {}
    s1.set_formula(12, 2, "$B$10*B11", h_fv.get("bear"), style=3)
    s1.set_formula(12, 3, "$B$10*C11", h_fv.get("base"), style=3)
    s1.set_formula(12, 4, "$B$10*D11", h_fv.get("bull"), style=3)
    s1.set_formula(12, 5, "C12*(1-$B$6)", val.get("buyUnder"), style=3)

    # Forward PE block (rows 14-18)
    s1.set_str(14, 1, "Method 2: Forward PE", style=1)
    s1.set_str(15, 1, "Forward EPS [ESTIMATE]", style=0)
    s1.set_num(15, 2, get_val(mi, "Forward PE", "forwardEPS"), style=2)
    s1.set_str(16, 1, "Reasonable P/E [ASSUMPTION]", style=0)
    s1.set_num(16, 2, get_val(mi, "Forward PE", "reasonablePEBear") or get_val(mi, "Forward PE", "reasonablePE"), style=2)
    s1.set_num(16, 3, get_val(mi, "Forward PE", "reasonablePE"), style=2)
    s1.set_num(16, 4, get_val(mi, "Forward PE", "reasonablePEBull") or get_val(mi, "Forward PE", "reasonablePE"), style=2)
    s1.set_str(17, 1, "Implied Valuation Range (Formula)", style=1)
    f_fv = fvs.get("Forward PE") or {}
    s1.set_formula(17, 2, "$B$15*B16", f_fv.get("bear"), style=3)
    s1.set_formula(17, 3, "$B$15*C16", f_fv.get("base"), style=3)
    s1.set_formula(17, 4, "$B$15*D16", f_fv.get("bull"), style=3)
    s1.set_formula(17, 5, "C17*(1-$B$6)", None, style=3)

    # PB / ROE block (rows 19-23)
    s1.set_str(19, 1, "Method 3: PB / ROE", style=1)
    s1.set_str(20, 1, "BVPS [FACT] / Normalized ROE [ASSUMPTION]", style=0)
    s1.set_num(20, 2, get_val(mi, "PB / ROE", "BVPS"), style=2)
    s1.set_num(20, 3, get_val(mi, "PB / ROE", "ROE"), style=5)
    s1.set_str(21, 1, "Reasonable P/B [ASSUMPTION]", style=0)
    s1.set_num(21, 2, get_val(mi, "PB / ROE", "reasonablePBBear") or get_val(mi, "PB / ROE", "reasonablePB"), style=2)
    s1.set_num(21, 3, get_val(mi, "PB / ROE", "reasonablePB"), style=2)
    s1.set_num(21, 4, get_val(mi, "PB / ROE", "reasonablePBBull") or get_val(mi, "PB / ROE", "reasonablePB"), style=2)
    s1.set_str(22, 1, "Implied Valuation Range (Formula)", style=1)
    pb_fv = fvs.get("PB / ROE") or {}
    s1.set_formula(22, 2, "$B$20*B21", pb_fv.get("bear"), style=3)
    s1.set_formula(22, 3, "$B$20*C21", pb_fv.get("base"), style=3)
    s1.set_formula(22, 4, "$B$20*D21", pb_fv.get("bull"), style=3)

    # DCF block (rows 24-30)
    s1.set_str(24, 1, "Method 4: Two-Stage DCF (5Y FCF + Terminal Value)", style=1)
    s1.set_str(25, 1, "Base FCF / Share [ASSUMPTION]", style=0)
    s1.set_num(25, 2, get_val(mi, "DCF", "freeCashFlow"), style=2)
    s1.set_str(26, 1, "5Y FCF CAGR [ASSUMPTION]", style=0)
    s1.set_num(26, 2, get_val(mi, "DCF", "growthRate"), style=5)
    s1.set_str(27, 1, "Discount Rate WACC [ASSUMPTION]", style=0)
    s1.set_num(27, 2, get_val(mi, "DCF", "discountRate"), style=5)
    s1.set_str(28, 1, "Terminal Growth g [ASSUMPTION]", style=0)
    s1.set_num(28, 2, get_val(mi, "DCF", "terminalGrowthRate"), style=5)
    s1.set_str(29, 1, "DCF Fair Value Base (Dynamic Formula)", style=1)
    dcf_fv = fvs.get("DCF") or {}
    dcf_formula = (
        "(B25*(1+B26)/(1+B27) + B25*(1+B26)^2/(1+B27)^2 + B25*(1+B26)^3/(1+B27)^3 "
        "+ B25*(1+B26)^4/(1+B27)^4 + B25*(1+B26)^5/(1+B27)^5 "
        "+ (B25*(1+B26)^5*(1+B28)/(B27-B28))/(1+B27)^5)"
    )
    s1.set_formula(29, 2, dcf_formula, dcf_fv.get("base"), style=3)

    # Reverse Valuation block (rows 32-36)
    rev = output_data.get("reverseValuation") or {}
    s1.set_str(31, 1, "Reverse Valuation (Implied by Current Price)", style=1)
    s1.set_str(32, 1, "Implied Trailing P/E (Formula)", style=0)
    s1.set_formula(32, 2, "B5/B10", rev.get("impliedTrailingPE"), style=3)
    s1.set_str(33, 1, "Implied Forward P/E (Formula)", style=0)
    s1.set_formula(33, 2, "B5/B15", rev.get("impliedForwardPE"), style=3)
    s1.set_str(34, 1, "Implied EPS at Base P/E (Formula)", style=0)
    s1.set_formula(34, 2, "B5/C11", rev.get("impliedEPSAtBasePE"), style=3)
    s1.set_str(35, 1, "Implied 5Y DCF FCF CAGR (Bisection Solver)", style=0)
    s1.set_num(35, 2, rev.get("impliedDcf5yFcfCagr"), style=6)

    # Sheet 2: Financial Quality Bridge
    s2 = SheetBuilder("Financial Quality")
    headers2 = ["Period", "Net Income", "EPS", "OCF", "CapEx (+)", "FCF (=OCF-CapEx)", "OCF/NI", "FCF/NI"]
    for idx, h in enumerate(headers2, start=1):
        s2.set_str(1, idx, h, style=1)
    for r_i, row in enumerate(output_data.get("financialQualityBridge") or [], start=2):
        comp = row.get("computed") or {}
        s2.set_str(r_i, 1, str(row.get("period") or ""), style=0)
        s2.set_num(r_i, 2, row.get("netIncome"), style=2)
        s2.set_num(r_i, 3, row.get("eps"), style=2)
        s2.set_num(r_i, 4, row.get("ocf"), style=2)
        s2.set_num(r_i, 5, row.get("capex"), style=2)
        s2.set_formula(r_i, 6, f"D{r_i}-E{r_i}", comp.get("fcf"), style=3)
        s2.set_formula(r_i, 7, f"IF(B{r_i}>0,D{r_i}/B{r_i},0)", comp.get("ocfToNetIncome"), style=6)
        s2.set_formula(r_i, 8, f"IF(B{r_i}>0,F{r_i}/B{r_i},0)", comp.get("fcfToNetIncome"), style=6)

    # Sheet 3: Sensitivity Matrices
    s3 = SheetBuilder("Sensitivity")
    pe_grid = (output_data.get("sensitivities") or {}).get("peGrid")
    s3.set_str(1, 1, "2D Sensitivity: EPS (Rows) x Reasonable P/E (Columns)", style=1)
    if pe_grid:
        s3.set_str(2, 1, "EPS \\ P/E", style=1)
        for c_i, pe in enumerate(pe_grid.get("peColumns") or [], start=2):
            s3.set_num(2, c_i, pe, style=2)
        for r_off, row in enumerate(pe_grid.get("rows") or [], start=3):
            s3.set_num(r_off, 1, row.get("eps"), style=2)
            for c_off, cached_v in enumerate(row.get("values") or [], start=2):
                col_l = col_letter(c_off)
                s3.set_formula(r_off, c_off, f"$A{r_off}*{col_l}$2", cached_v, style=3)

    # Sheet 4: Model Audit
    s4 = SheetBuilder("Model Audit")
    audit = output_data.get("audit") or {}
    s4.set_str(1, 1, "Model Audit Status", style=1)
    s4.set_str(1, 2, str(audit.get("status") or "UNKNOWN"), style=4 if audit.get("criticalCount") else 1)
    s4.set_str(2, 1, "CRITICAL Count", style=1)
    s4.set_num(2, 2, audit.get("criticalCount", 0), style=3)
    s4.set_str(3, 1, "WARN Count", style=1)
    s4.set_num(3, 2, audit.get("warnCount", 0), style=3)
    for idx, h in enumerate(["Severity", "Rule", "Path", "Message"], start=1):
        s4.set_str(5, idx, h, style=1)
    for r_i, f in enumerate(audit.get("findings") or [], start=6):
        st = 4 if f.get("severity") in ("CRITICAL", "WARN") else 0
        s4.set_str(r_i, 1, f.get("severity", ""), style=st)
        s4.set_str(r_i, 2, f.get("rule", ""), style=0)
        s4.set_str(r_i, 3, f.get("path", ""), style=0)
        s4.set_str(r_i, 4, f.get("message", ""), style=0)

    sheets = [s1, s2, s3, s4]
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    wb_sheets = []
    wb_rels = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
        '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
    ]
    for i, sh in enumerate(sheets, start=1):
        content_types.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
        wb_sheets.append(f'<sheet name="{xml_escape(sh.name)}" sheetId="{i}" r:id="rId{i}"/>')
        wb_rels.append(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
        )
    content_types.append("</Types>")
    wb_rels.append("</Relationships>")

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets>{"".join(wb_sheets)}</sheets></workbook>'
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "".join(content_types))
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", "".join(wb_rels))
        zf.writestr("xl/styles.xml", STYLES_XML)
        for i, sh in enumerate(sheets, start=1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", sh.to_xml())
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Export valuation output JSON to dynamic-formula .xlsx")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    with open(args.input, encoding="utf-8-sig") as handle:
        data = json.load(handle)
    written = build_workbook_from_output(data, args.output)
    print(json.dumps({"ok": True, "xlsxPath": written}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
