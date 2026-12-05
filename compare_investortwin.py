import os
import subprocess
from datetime import datetime
from pathlib import Path

# 常見設定檔清單（可依專案實際檔名增減）
CONFIG_FILES = [
    "requirements.txt",
    "pyproject.toml",
    "package.json",
    "docker-compose.yml",
    "config.yaml",
    "config.yml",
    "config.json",
    "settings.py",
    ".env.example",
]


def run_git(args):
    """執行 Git 指令並回傳輸出結果"""
    result = subprocess.run(
        ["git"] + args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def detect_remote_branch():
    """自動偵測 GitHub 預設分支 (main 或 master)"""
    code, out, _ = run_git(["symbolic-ref", "refs/remotes/origin/HEAD"])
    if code == 0 and out:
        return out.replace("refs/remotes/", "")
    for candidate in ["origin/main", "origin/master"]:
        c, _, _ = run_git(["rev-parse", "--verify", candidate])
        if c == 0:
            return candidate
    return None


def parse_env_keys(filepath):
    """僅讀取 .env 類檔案的變數名稱，避免外洩機密數值"""
    keys = set()
    if not Path(filepath).exists():
        return keys
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key = line.split("=", 1)[0].strip()
            if key:
                keys.add(key)
    return keys


def main():
    # 確認目前目錄是否為 Git 儲存庫
    code, _, err = run_git(["rev-parse", "--is-inside-work-tree"])
    if code != 0:
        print("錯誤：目前資料夾不是 Git 儲存庫，請將腳本放在 InvestorTwin 專案根目錄下執行。")
        return

    print("正在從 GitHub (origin) 抓取最新資訊...")
    fetch_code, _, fetch_err = run_git(["fetch", "origin", "--prune"])

    remote_branch = detect_remote_branch()
    if not remote_branch:
        print("錯誤：找不到遠端分支 (origin/main 或 origin/master)。")
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_name = f"diff_report_{timestamp}.md"
    lines = []

    lines.append(f"# InvestorTwin 差異比對報告")
    lines.append(f"- 產生時間：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"- 本地路徑：{os.getcwd()}")
    lines.append(f"- 比對基準：{remote_branch}")
    if fetch_code != 0:
        lines.append(f"- [警告] git fetch 失敗：{fetch_err}")
    lines.append("")

    # 1. 分支狀態
    _, current_branch, _ = run_git(["branch", "--show-current"])
    _, all_branches, _ = run_git(["branch", "-vv"])
    lines.append("## 1. 分支狀態")
    lines.append(f"- 目前所在分支：`{current_branch}`")
    lines.append("```text")
    lines.append(all_branches or "(無分支資訊)")
    lines.append("```")
    lines.append("")

    # 2. 本地尚未提交的修改
    _, status_out, _ = run_git(["status", "--short"])
    lines.append("## 2. 本地未提交或未追蹤檔案 (git status)")
    lines.append("```text")
    lines.append(status_out if status_out else "(工作區乾淨，無未提交修改)")
    lines.append("```")
    lines.append("")

    # 3. Commit 版本落差
    _, log_out, _ = run_git(
        ["log", "--oneline", "--left-right", "--graph", f"HEAD...{remote_branch}"]
    )
    lines.append(f"## 3. 版本提交落差 (< 為本地獨有，> 為 GitHub 獨有)")
    lines.append("```text")
    lines.append(log_out if log_out else "(本地與 GitHub 的 Commit 完全一致)")
    lines.append("```")
    lines.append("")

    # 4. 檔案差異總覽
    _, diff_stat, _ = run_git(["diff", "--stat", remote_branch])
    lines.append(f"## 4. 檔案變動清單 (本地 vs {remote_branch})")
    lines.append("```text")
    lines.append(diff_stat if diff_stat else "(與遠端分支無檔案內容差異)")
    lines.append("```")
    lines.append("")

    # 5. 設定檔差異明細
    lines.append("## 5. 設定檔差異明細")
    found_config_diff = False
    for cfg in CONFIG_FILES:
        _, cfg_diff, _ = run_git(["diff", remote_branch, "--", cfg])
        if cfg_diff:
            found_config_diff = True
            lines.append(f"### `{cfg}`")
            lines.append("```diff")
            lines.append(cfg_diff)
            lines.append("```")
    if not found_config_diff:
        lines.append("常見設定檔與遠端分支無差異。")
    lines.append("")

    # 6. .env 變數安全檢查 (僅比對 Key)
    lines.append("## 6. .env 變數名稱檢查 (已隱藏數值)")
    env_keys = parse_env_keys(".env")
    example_keys = parse_env_keys(".env.example")
    if env_keys or example_keys:
        only_in_env = sorted(env_keys - example_keys)
        only_in_example = sorted(example_keys - env_keys)
        lines.append(f"- 僅存在於本地 `.env` 的變數：{only_in_env if only_in_env else '無'}")
        lines.append(f"- 僅存在於 `.env.example` 的變數：{only_in_example if only_in_example else '無'}")
    else:
        lines.append("專案根目錄未偵測到 `.env` 或 `.env.example`。")

    # 寫入報告檔案
    Path(report_name).write_text("\n".join(lines), encoding="utf-8")
    print(f"比對完成！報告已輸出至：{report_name}")


if __name__ == "__main__":
    main()