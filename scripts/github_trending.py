"""
GitHub Trending 页面抓取。

每个榜单（daily / weekly / monthly）对应一页，GitHub 单页最多 25 个项目。
GitHub 对来自数据中心 IP（如 GitHub Actions runner）的请求偶尔会返回不含项目列表的页面，
因此这里对失败做了重试，并把每次失败的 HTTP 状态 / 页面标题打印出来，便于在 CI 日志中定位。
"""

import time

import requests
from bs4 import BeautifulSoup

TRENDING_URL = "https://github.com/trending"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}
MAX_ATTEMPTS = 3
RETRY_WAIT_SECONDS = (5, 15, 30)  # 第 n 次失败后等待的秒数


def _parse_articles(articles):
    """把 article.Box-row 节点列表解析成项目字典列表。"""
    projects = []
    for art in articles:
        title_a = art.select_one('h2 a')
        if title_a is None or not title_a.get('href'):
            continue

        name = title_a.get_text(strip=True).replace(' ', '').replace('\n', '')
        link = "https://github.com" + title_a['href']

        desc_elem = art.select_one('p')
        desc = desc_elem.get_text(strip=True) if desc_elem else ""

        # 获取用户名（从链接中提取）
        user_name = name.split('/')[0] if '/' in name else ""

        # 获取编程语言
        language_elem = art.select_one('span[itemprop="programmingLanguage"]')
        language = language_elem.get_text(strip=True) if language_elem else ""

        stats = art.select('a.Link--muted')
        total_stars = stats[0].get_text(strip=True) if len(stats) > 0 else "0"
        added_elem = art.select_one('span.d-inline-block.float-sm-right')
        added_stars = added_elem.get_text(strip=True) if added_elem else "0 stars"

        projects.append({
            "name": name,
            "link": link,
            "desc": desc,
            "user_name": user_name,
            "language": language,
            "total_stars": total_stars,
            "added_stars": added_stars
        })
    return projects


def fetch_trending(since):
    """
    从 GitHub Trending 页面抓取一个榜单

    Args:
        since (str): 时间范围 ('daily', 'weekly', 'monthly')

    Returns:
        list: 包含项目信息的字典列表；多次重试后仍失败则返回空列表
    """
    url = f"{TRENDING_URL}?since={since}"

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            res = requests.get(url, headers=HEADERS, timeout=30)
            res.raise_for_status()
            soup = BeautifulSoup(res.text, 'html.parser')

            articles = soup.select('article.Box-row')
            if articles:
                if attempt > 1:
                    print(f"[{since}] 第 {attempt} 次尝试抓取成功")
                return _parse_articles(articles)

            # HTTP 200 但页面里没有项目：多半是限流页 / 拦截页，或页面结构变化
            title = soup.title.get_text(strip=True) if soup.title else "(无标题)"
            print(f"[{since}] 第 {attempt}/{MAX_ATTEMPTS} 次：HTTP 200 但页面中没有项目"
                  f"（页面标题: {title[:60]}），疑似被限流或页面结构变化")

        except Exception as e:
            print(f"[{since}] 第 {attempt}/{MAX_ATTEMPTS} 次抓取失败: {e}")

        if attempt < MAX_ATTEMPTS:
            time.sleep(RETRY_WAIT_SECONDS[attempt - 1])

    print(f"[{since}] 抓取失败，已尝试 {MAX_ATTEMPTS} 次")
    return []
