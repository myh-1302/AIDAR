#!/usr/bin/env python3
"""
X/Twitter 帖子爬取工具（精简版）
- 输入 cookies → 爬取用户帖子 → LLM 提取结构化数据
- 图片/视频独立链接，日期带年份
"""

import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from openai import AsyncOpenAI
from dotenv import load_dotenv
load_dotenv()
# ── Cookies ──────────────────────────────────────────────

def load_cookies(source: str) -> list[dict]:
    """加载 cookies：支持 JSON 文件路径或 JSON 字符串"""
    path = Path(source)
    if path.exists():
        data = json.loads(path.read_text())
    else:
        data = json.loads(source)

    if isinstance(data, dict):
        items = data.get("cookies", [])
    elif isinstance(data, list):
        items = data
    else:
        raise ValueError("Cookies 格式错误：需为 JSON 数组或含 cookies 字段的对象")

    same_site_map = {"no_restriction": "None", "unspecified": "Lax",
                     "lax": "Lax", "strict": "Strict", "none": "None"}
    clean = []
    for c in items:
        domain = (c.get("domain", "") or "").lstrip(".")
        name, value = c.get("name", ""), c.get("value", "")
        if not domain or not name:
            continue
        clean.append({
            "name": name, "value": value, "domain": domain,
            "path": c.get("path", "/"),
            "secure": c.get("secure", False),
            "sameSite": same_site_map.get(c.get("sameSite", "Lax"), "Lax"),
        })
    return clean


# ── 爬取 ──────────────────────────────────────────────────

async def fetch_tweets_markdown(username: str, cookies_source: str,
                                 max_scroll: int = 15) -> str:
    """用 crawl4ai 爬取 X 用户主页，返回 markdown"""
    cookies = load_cookies(cookies_source)

    browser_config = BrowserConfig(
        headless=True,
        viewport_width=1920, viewport_height=1080,
        user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                     "AppleWebKit/537.36 (KHTML, like Gecko) "
                     "Chrome/125.0.0.0 Safari/537.36"),
        cookies=cookies,
    )

    async with AsyncWebCrawler(config=browser_config) as crawler:
        url = f"https://x.com/{username}"
        config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            page_timeout=120_000,
            scan_full_page=True,
            scroll_delay=2.5,
            wait_for="article[data-testid='tweet']",
            remove_overlay_elements=True,
        )
        result = await crawler.arun(url=url, config=config)
        if not result.success:
            raise RuntimeError(f"爬取失败: {result.error_message}")
        return result.markdown


# ── LLM 结构化提取 ───────────────────────────────────────

EXTRACTION_PROMPT = """你是一个精确的推文数据提取器。从以下 X.com 用户主页的 markdown 内容中，提取所有可见推文的结构化数据。

要求：
1. 日期必须包含年份（从推文 URL 中的 Snowflake ID 推算，或保留原文日期并标注年份为 2025/2026 当前年）
2. 图片链接提取到 images 数组（pbs.twimg.com/media/ 开头的图片 URL，非头像）
3. 视频链接提取到 videos 数组（amplify_video_thumb 或 video 相关链接）
4. 互动数据中的 K/M 等单位转换为纯数字（如 19K → 19000）
5. 只返回 JSON，不要任何其他文字

返回格式：
```json
[
  {
    "id": "推文数字ID",
    "url": "推文链接",
    "author": {"name": "显示名称", "username": "用户名"},
    "text": "推文纯文本内容",
    "date": "YYYY-MM-DD",
    "images": ["图片链接1", "图片链接2"],
    "videos": ["视频链接1"],
    "metrics": {"replies": 9, "reposts": 10, "likes": 290, "views": 19000}
  }
]
```

以下是 markdown 内容：
"""


def build_llm_client() -> AsyncOpenAI:
    api_key = os.getenv("DEEPSEEK_API_KEY")
    base_url = os.getenv("DEEPSEEK_API_URL")
    if not api_key:
        raise RuntimeError("请设置 DEEPSEEK_API_KEY 环境变量")
    return AsyncOpenAI(api_key=api_key, base_url=base_url)


async def extract_tweets_via_llm(markdown: str, model: str = "") -> list[dict]:
    """用 LLM 从 markdown 提取结构化推文数据"""
    client = build_llm_client()
    model = model or os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro")
    # 截断过长内容（保留前 60K 字符）
    truncated = markdown[:60_000]

    resp = await client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": EXTRACTION_PROMPT + truncated}],
        temperature=0.0,
    )
    content = resp.choices[0].message.content.strip()
    # 去掉可能的 markdown 代码块包裹
    if content.startswith("```"):
        content = content.split("\n", 1)[1]
        if content.endswith("```"):
            content = content[:-3]
    return json.loads(content)


# ── 后处理 ────────────────────────────────────────────────

def post_process(tweets: list[dict]) -> list[dict]:
    """标准化字段、按日期降序"""
    for t in tweets:
        t.setdefault("images", [])
        t.setdefault("videos", [])
        t.setdefault("metrics", {})
        author = t.setdefault("author", {})
        author.setdefault("name", "")
        author.setdefault("username", "")
        t["date"] = normalize_date(t.get("date", ""), t.get("id", ""))

    tweets.sort(key=lambda t: t.get("date", ""), reverse=True)
    return tweets


def normalize_date(date_str: str, tweet_id: str) -> str:
    """将各种日期格式统一为 YYYY-MM-DD"""
    from datetime import datetime as dt
    import re

    # 已是 YYYY-MM-DD
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return date_str
    # ISO 格式
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})T', date_str)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    # Snowflake ID 推算
    if tweet_id and tweet_id.isdigit():
        ts_ms = (int(tweet_id) >> 22) + 1288834974657
        return dt.fromtimestamp(ts_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
    # 兜底：返回原文
    return date_str


# ── 主入口 ────────────────────────────────────────────────

async def scrape(username: str, cookies_source: str,
                 max_tweets: int = 30, llm_model: str = "") -> list[dict]:
    """
    爬取 X/Twitter 用户帖子

    参数:
        username:      用户名（不含 @）
        cookies_source: cookies JSON 文件路径 或 JSON 字符串
        max_tweets:    最大返回条数
        llm_model:     LLM 模型名

    返回:
        list[dict] - 结构化推文列表
    """
    print(f"🔍 爬取 @{username} ...")
    markdown = await fetch_tweets_markdown(username, cookies_source)

    print(f"🤖 LLM 提取结构化数据 ...")
    tweets = await extract_tweets_via_llm(markdown, llm_model)

    tweets = post_process(tweets)
    tweets = tweets[:max_tweets]

    print(f"✅ 获取 {len(tweets)} 条推文")
    return tweets


# ── CLI ───────────────────────────────────────────────────

async def main():
    import argparse
    parser = argparse.ArgumentParser(description="X/Twitter 帖子爬取工具")
    parser.add_argument("username", help="用户名（不含 @）")
    parser.add_argument("-c", "--cookies", required=True,
                        help="Cookies JSON 文件路径或 JSON 字符串")
    parser.add_argument("-n", "--max-tweets", type=int, default=30)
    parser.add_argument("-m", "--model", default="deepseek-v4-flash", help="LLM 模型名")
    parser.add_argument("-o", "--output", default=None, help="输出 JSON 文件路径（默认: {username}_YYYYMMDD.json）")
    args = parser.parse_args()

    tweets = await scrape(
        username=args.username.lstrip("@"),
        cookies_source=args.cookies,
        max_tweets=args.max_tweets,
        llm_model=args.model,
    )

    output = json.dumps(tweets, ensure_ascii=False, indent=2)
    out_file = args.output or f"{args.username.lstrip('@')}_{datetime.now().strftime('%Y%m%d')}.json"
    Path(out_file).write_text(output, encoding="utf-8")
    print(f"📄 已保存到 {out_file}")


if __name__ == "__main__":
    asyncio.run(main())
