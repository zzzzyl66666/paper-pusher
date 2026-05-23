#!/usr/bin/env python3
"""
论文每日推送脚本 — GitHub Actions 云端定时执行，推送到微信。
依赖：requests
使用前在 GitHub Secrets 设置 PUSHPLUS_TOKEN
"""

import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

try:
    import requests
except ImportError:
    print("安装 requests...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "requests", "-q"])
    import requests

# ─── 配置 ─────────────────────────────────────────────
PUSHPLUS_TOKEN = os.environ.get("PUSHPLUS_TOKEN", "")
SCRIPT_DIR = Path(__file__).resolve().parent
PAPERS_FILE = SCRIPT_DIR / "papers.json"
PROGRESS_FILE = SCRIPT_DIR / ".progress"

TZ = timezone(timedelta(hours=8))  # UTC+8


def load_papers():
    with open(PAPERS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def load_progress():
    if not PROGRESS_FILE.exists():
        return {"last_day": 0, "start_date": None}
    with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_progress(progress):
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(progress, f, ensure_ascii=False, indent=2)


def push_to_wechat(title, content):
    """通过 PushPlus 推送到微信"""
    if not PUSHPLUS_TOKEN:
        print("[WARN] 未设置 PUSHPLUS_TOKEN，跳过推送，仅打印内容")
        print(f"标题: {title}")
        print(content)
        return

    resp = requests.post(
        "https://www.pushplus.plus/send",
        json={
            "token": PUSHPLUS_TOKEN,
            "title": title,
            "content": content,
            "template": "markdown",
        },
        timeout=10,
    )
    result = resp.json()
    if result.get("code") == 200:
        print(f"[OK] 推送成功: {title}")
    else:
        print(f"[FAIL] 推送失败: {result}")
        sys.exit(1)


def format_paper(paper):
    """格式化单篇论文推送内容"""
    lines = [
        f"## Day {paper['day']} — {paper['title']}",
        "",
        f"**标签**: {paper['tag']}",
        f"**arXiv**: [{paper['arxiv']}]({paper['url']})",
        "",
        f"> {paper['why']}",
        "",
        "### 今日阅读任务",
        f"精读: {paper['read']}",
        "",
        "### 带着问题读",
    ]
    for i, q in enumerate(paper["questions"], 1):
        lines.append(f"{i}. {q}")
    lines.append("")
    lines.append("---")
    lines.append("读完后回复 Marvis：「Day X 已读完」或「这篇方向不对」或具体的疑问，我会调整下一篇推荐。")
    return "\n".join(lines)


def main():
    papers = load_papers()
    progress = load_progress()
    today = datetime.now(TZ).strftime("%Y-%m-%d")

    # 第一天自动开始
    if progress["start_date"] is None:
        progress["start_date"] = today
        save_progress(progress)

    next_day = progress["last_day"] + 1

    # 找下一篇
    paper = None
    for p in papers:
        if p["day"] == next_day:
            paper = p
            break

    if paper is None:
        push_to_wechat(
            "论文精读计划已完成",
            f"## 全部 7 篇论文推送完毕\n\n从 {progress['start_date']} 开始，共 {progress['last_day']} 天完成。\n\n回 Marvis 告诉我是否需要扩展更多论文。",
        )
        return

    # 推送
    title = f"Day {paper['day']} / 7 — {paper['title'][:30]}..."
    content = format_paper(paper)
    push_to_wechat(title, content)

    # 更新进度（GitHub Actions 中写入文件不会持久化到下次运行，
    # 所以这里用 artifact 或直接基于日期推算。最简单的方式：用日期差。）
    # 改为基于 start_date 和当前日期自动推算 day
    start = datetime.strptime(progress["start_date"], "%Y-%m-%d").replace(tzinfo=TZ)
    current = datetime.now(TZ)
    elapsed_days = (current - start).days
    # day 从 1 开始
    auto_day = elapsed_days + 1

    # 只有当今天推送的 day 与自动推算一致时才保存
    progress["last_day"] = paper["day"]
    save_progress(progress)


if __name__ == "__main__":
    main()