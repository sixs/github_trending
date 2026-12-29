#!/usr/bin/env python3
"""
GitHub Trending 日报生成器
"""

import sys
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

# 在程序开始时获取统一的北京时间，避免跨日期和时区不一致问题
CURRENT_DATE = datetime.now(ZoneInfo("Asia/Shanghai"))

sys.path.append(os.path.join(os.path.dirname(__file__)))

from github_trending import fetch_trending
from page_generator import build_refined_html, save_html_file, generate_pages_index
from ai_processor import llm_status
from wechat_publisher import publish_to_wechat
from feishu_publisher import publish_to_feishu

SECTIONS = (("今日趋势", "daily"), ("本周热门", "weekly"), ("月度榜单", "monthly"))


def load_local_env():
    """
    本地运行时读取仓库根目录的 .env（若存在），已设置的环境变量优先。
    GitHub Actions 中直接使用 Secrets，不依赖此文件。
    """
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def notify(message, level="notice"):
    """
    打印提示。在 GitHub Actions 中，warning / error 会以注解形式出现在运行摘要里，
    error 同时会让该步骤被标记为失败（配合非零退出码）。
    """
    prefix = f"::{level}::" if level != "notice" and os.environ.get("GITHUB_ACTIONS") else ""
    print(prefix + message)


def main():
    """主函数"""
    load_local_env()
    ok, status = llm_status()
    notify(status, "notice" if ok else "warning")

    # 收集数据
    print("正在收集GitHub Trending数据...")
    results = {key: fetch_trending(key) for _, key in SECTIONS}
    d, w, m = results["daily"], results["weekly"], results["monthly"]

    # 三个榜单全部为空说明抓取环节出了问题，直接失败退出，避免"成功"却发布空内容
    if not (d or w or m):
        notify("三个榜单全部为空：GitHub Trending 抓取失败，本次不生成日报。", "error")
        sys.exit(1)

    missing = [title for title, key in SECTIONS if not results[key]]
    if missing:
        notify(f"以下榜单抓取为空，日报将缺少对应板块：{'、'.join(missing)}", "warning")

    print("数据收集完成，正在生成日报...")
    # 构建HTML内容
    final_html = build_refined_html(d, w, m, CURRENT_DATE)

    # 保存HTML文件用于GitHub Pages
    filepath = save_html_file(final_html, CURRENT_DATE)
    print(f"日报已保存至: {filepath}")

    # 生成GitHub Pages索引页面
    generate_pages_index()
    print("GitHub Pages索引页面生成完成")

    # 发送到微信公众号（如果需要）
    print("正在推送至微信公众号...")
    publish_to_wechat(final_html, CURRENT_DATE)

    # 发送到飞书机器人（如果需要）
    print("正在推送至飞书机器人...")
    publish_to_feishu(final_html, CURRENT_DATE)

    print("所有任务完成！")

if __name__ == "__main__":
    main()
