#!/usr/bin/env python3
"""
只测试爬取（不调 LLM 提取），直接看 RSS/API 返回的原始数据。
"""
import asyncio, sys, json
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).parent))
from dotenv import load_dotenv; load_dotenv()

from aidar.radar.source_config import load_sources
from aidar.radar.crawlers.blog_crawler import _parse_rss, _fetch_urls_http
from aidar.radar.crawlers.paper_crawler import _parse_arxiv_rss, PaperCrawler
from aidar.radar.crawlers.social_crawler import _find_cookies

SEP = "=" * 60


async def test_blog_rss():
    """只测 RSS 解析 + HTTP 抓取，不调 LLM."""
    print(f"\n{SEP}\n1. Blog RSS 解析\n{SEP}")
    sources = load_sources("sources.json")
    for s in sources:
        if s.category != "blog": continue
        for ch in s.channels:
            if ch.platform != "rss" or not ch.url: continue
            print(f"  RSS: {ch.url}")
            entries = _parse_rss(ch.url)
            print(f"  → {len(entries)} 条")
            for e in entries[:3]:
                print(f"    [{e['date']}] {e['title'][:70]}")
                print(f"     url: {e['url'][:80]}")
                print(f"     summary: {e['summary'][:100]}")
                print()

    # 只抓取前 3 个 URL，展示返回内容
    if entries:
        print(f"\n{SEP}\n2. HTTP 抓取 (前 3 个 URL)\n{SEP}")
        urls = [e["url"] for e in entries[:3] if e["url"]]
        results = await _fetch_urls_http(urls)
        for r in results:
            print(f"  URL: {r['url'][:80]}")
            print(f"  success: {r['success']}  error: {r.get('error','')[:80]}")
            if r["success"]:
                print(f"  title: {r['title'][:80]}")
                print(f"  markdown ({len(r['markdown'])} chars): {r['markdown'][:200]}")
            print()


async def test_paper_rss():
    """只测 arXiv RSS 解析 + 单篇 MinerU."""
    print(f"\n{SEP}\n3. arXiv RSS 解析\n{SEP}")
    sources = load_sources("sources.json")
    for s in sources:
        if s.category != "paper": continue
        for ch in s.channels:
            if "arxiv" not in (ch.url or "").lower(): continue
            print(f"  RSS: {ch.url}")
            papers = _parse_arxiv_rss(ch.url)
            print(f"  → {len(papers)} 篇")
            for p in papers[:3]:
                print(f"    [{p['date']}] {p['arxiv_id']}  {p['title'][:60]}")
                print(f"     authors: {', '.join(p['authors'][:3])}")
                print(f"     abstract: {p['abstract'][:150]}")
                print()

    if papers:
        print(f"\n{SEP}\n4. MinerU 单篇测试\n{SEP}")
        p = papers[0]
        print(f"  arxiv_id: {p['arxiv_id']}")
        print(f"  title: {p['title']}")
        crawler = PaperCrawler()
        md = await crawler._parse_with_mineru(p["arxiv_id"])
        if md:
            print(f"  ✓ MinerU 返回 {len(md)} chars")
            print(f"  {md[:300]}")
        else:
            print(f"  ✗ MinerU 返回空 (可能无 API key 或论文未缓存)")


async def test_hf_api():
    """只测 HuggingFace API."""
    print(f"\n{SEP}\n5. HuggingFace API\n{SEP}")

    import os
    for k in ("HTTP_PROXY","HTTPS_PROXY","http_proxy","https_proxy","ALL_PROXY","all_proxy"):
        os.environ.pop(k, None)

    from huggingface_hub import HfApi
    api = HfApi()

    print("  ── Models (trending, top 5) ──")
    for m in list(api.list_models(sort="trending_score", limit=5)):
        print(f"    {m.id}")
        print(f"      downloads: {m.downloads_all_time or 0}  likes: {m.likes or 0}")
        print(f"      tags: {m.tags[:5]}")

    print("\n  ── Datasets (trending, top 5) ──")
    for d in list(api.list_datasets(sort="trending_score", limit=5)):
        print(f"    {d.id}")
        print(f"      downloads: {d.downloads_all_time or 0}  likes: {d.likes or 0}")
        print(f"      desc: {(d.description or '')[:100]}")

    print("\n  ── Models (last modified, top 5) ──")
    for m in list(api.list_models(sort="last_modified", limit=5)):
        print(f"    {m.id}  (modified: {str(m.last_modified)[:10]})")
        print(f"      downloads: {m.downloads_all_time or 0}  likes: {m.likes or 0}")


async def main():
    print(f"爬虫数据抓取测试 — {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    await test_blog_rss()
    await test_paper_rss()
    await test_hf_api()

    print(f"\n{SEP}\n6. Social 状态\n{SEP}")
    cookies = _find_cookies()
    print(f"  cookies: {'✓ ' + str(cookies) if cookies else '✗'}")
    try:
        import crawl4ai; print(f"  crawl4ai: ✓")
    except ImportError:
        print(f"  crawl4ai: ✗")
    print(f"\n{SEP}\n完成\n{SEP}")

asyncio.run(main())
