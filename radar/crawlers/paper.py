"""Paper crawler: arXiv API → LLM selection → MinerU batch → LLM extract."""

from __future__ import annotations

import asyncio
import re
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

import httpx

from radar.crawlers.base import BaseCrawler
from radar.types import ProcessedItem, ExtractedFields, SourceConfig
from radar.storage.state_manager import StateManager

ARXIV_API = "https://export.arxiv.org/api/query"


class PaperCrawler(BaseCrawler):
    """Crawl arXiv papers via API with intelligent selection pipeline:

    Phase 1: Fetch papers via arXiv API → collect metadata
    Phase 2: LLM picks 3 relevant + 2 novel based on USER.md
    Phase 3: MinerU API batch parse selected papers
    Phase 4: LLM extracts structured report from full markdown
    """

    content_type = "paper"

    def __init__(self, store, state):
        super().__init__(store, state)
        from radar.processors.llm_client import LLMClient
        from radar.processors.paper_processor import PaperProcessor
        self.llm = LLMClient(model="deepseek-chat")
        self.processor = PaperProcessor(store, self.llm)

    async def crawl(self, source: SourceConfig) -> list[ProcessedItem]:
        # Build arXiv API query from source config
        arxiv_query = self._build_query(source)
        if not arxiv_query:
            return []

        print(f"  📡 Querying arXiv API: {arxiv_query}")
        papers_meta = await self._fetch_arxiv_api(arxiv_query, max_results=100)
        if not papers_meta:
            print(f"  No new papers from arXiv API")
            return []

        # Fetch venue info (accepted papers to top conferences)
        venue_map = await self._fetch_venue_info()
        for p in papers_meta:
            venue = venue_map.get(p["arxiv_id"], "")
            p["venue"] = venue

        venue_count = sum(1 for p in papers_meta if p.get("venue"))
        print(f"  📋 {len(papers_meta)} new papers ({venue_count} from top venues), sending to LLM...")

        # Phase 2: LLM selects 3 relevant + 2 novel
        selected = await self._llm_select_papers(papers_meta)
        if not selected:
            selected = [p | {"reason": "fallback"} for p in papers_meta[:5]]

        print(f"  ✅ LLM selected {len(selected)} papers")

        # Phase 3: MinerU API batch for selected papers
        selected = await self.processor.mineru_batch(selected)

        # Phase 4: LLM extract + assemble reports (parallel)
        items = []
        tasks = [self._process_one(p, source) for p in selected]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for p, result in zip(selected, results):
            if isinstance(result, Exception):
                print(f"  ⚠️ Failed {p['arxiv_id']}: {result}")
                result = {}
            item = self._build_item(p, result, source)
            items.append(item)
            self.state.mark_seen(f"arxiv:{p['arxiv_id']}")

        print(f"  ✅ {source.name}: {len(items)} papers done")
        return items

    # ── arXiv API ─────────────────────────────────────────────

    def _build_query(self, source: SourceConfig) -> str | None:
        """Build arXiv API search query from source config.

        Source can provide:
        - source.raw.get('arxiv_query'): explicit query like 'cat:cs.AI'
        - channel.url with RSS URL like 'https://rss.arxiv.org/rss/cs.AI' → extract 'cat:cs.AI'
        - channel.query: explicit query string
        """
        raw = getattr(source, 'raw', {}) or {}
        if raw.get("arxiv_query"):
            return raw["arxiv_query"]

        ch = source.channel
        if ch:
            if getattr(ch, 'query', ''):
                return ch.query
            url = getattr(ch, 'url', '')
            if url:
                return self._url_to_query(url)

        for ch in source.channels:
            if getattr(ch, 'query', ''):
                return ch.query
            url = getattr(ch, 'url', '')
            if url:
                return self._url_to_query(url)

        return None

    @staticmethod
    def _url_to_query(url: str) -> str | None:
        """Convert arXiv RSS URL to API query. E.g. rss/cs.AI → cat:cs.AI."""
        m = re.search(r'rss/([a-z\-]+\.[A-Z]{2,3})', url)
        if m:
            return f"cat:{m.group(1)}"
        m = re.search(r'api/query\?search_query=([^&]+)', url)
        if m:
            from urllib.parse import unquote
            return unquote(m.group(1))
        return None

    async def _fetch_arxiv_api(self, query: str, max_results: int = 100) -> list[dict]:
        """Fetch paper metadata from arXiv API, sorted by submission date descending."""
        papers = []

        params = {
            "search_query": query,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": str(max_results),
        }

        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(30)) as client:
                resp = await client.get(ARXIV_API, params=params)
                if resp.status_code != 200:
                    print(f"  ⚠️ arXiv API returned {resp.status_code}")
                    return papers

                root = ET.fromstring(resp.text)
                ns = {
                    "atom": "http://www.w3.org/2005/Atom",
                    "arxiv": "http://arxiv.org/schemas/atom",
                }

                for entry in root.findall("atom:entry", ns):
                    id_url = entry.find("atom:id", ns)
                    if id_url is None:
                        continue

                    arxiv_id = self._extract_id_from_url(id_url.text or "")
                    if not arxiv_id:
                        continue

                    # Skip if already seen
                    if not self.state.is_new(f"arxiv:{arxiv_id}"):
                        continue

                    title = entry.find("atom:title", ns)
                    summary = entry.find("atom:summary", ns)
                    authors = entry.findall("atom:author", ns)
                    published = entry.find("atom:published", ns)
                    pdf_link = None
                    for link in entry.findall("atom:link", ns):
                        if link.get("title") == "pdf":
                            pdf_link = link.get("href")
                            break

                    author_names = []
                    for a in authors:
                        name = a.find("atom:name", ns)
                        if name is not None and name.text:
                            author_names.append(name.text.strip())

                    pub_date = published.text[:10] if published is not None and published.text else date.today().isoformat()

                    papers.append({
                        "arxiv_id": arxiv_id,
                        "title": title.text.strip() if title is not None and title.text else "",
                        "authors": ", ".join(author_names),
                        "abstract": self._clean_abstract(summary.text if summary is not None else ""),
                        "pdf_url": pdf_link or f"https://arxiv.org/pdf/{arxiv_id}",
                        "date": pub_date,
                    })

        except Exception as e:
            print(f"  ⚠️ arXiv API error: {e}")
            return []

        return papers

    @staticmethod
    def _extract_id_from_url(url: str) -> str | None:
        m = re.search(r'arxiv\.org/abs/([\w.\-]+)', url)
        return m.group(1) if m else None

    # ── LLM Selection ────────────────────────────────────────

    async def _llm_select_papers(self, papers: list[dict]) -> list[dict] | None:
        """LLM reads USER.md + paper list → selects 3 relevant + 2 novel."""
        from radar.processors.prompts import paper_selection_prompt
        user_md = self._read_user_md()
        papers_text = self._format_papers_for_llm(papers)
        prompt = paper_selection_prompt(user_md=user_md, papers_text=papers_text)

        try:
            result = await asyncio.wait_for(
                self.llm.extract_json(prompt, "", max_tokens=2000),
                timeout=60,
            )
            if isinstance(result, list) and len(result) > 0:
                llm_map = {r["arxiv_id"]: r for r in result if "arxiv_id" in r}
                selected = []
                for p in papers:
                    if p["arxiv_id"] in llm_map:
                        llm = llm_map[p["arxiv_id"]]
                        selected.append({
                            **p,
                            "title_cn": llm.get("title_cn", p["title"]),
                            "abstract_cn": llm.get("abstract_cn", ""),
                            "reason": llm.get("reason", ""),
                        })
                return selected if selected else None
        except Exception as e:
            print(f"  ⚠️ LLM selection failed: {e}")
        return None

    def _format_papers_for_llm(self, papers: list[dict]) -> str:
        lines = []
        for i, p in enumerate(papers, 1):
            venue = f" 🏆{p['venue']}" if p.get("venue") else ""
            lines.append(
                f"{i}. [{p['arxiv_id']}]{venue} {p['title']}\n"
                f"   {p['abstract'][:150]}\n"
            )
        return "\n".join(lines)

    @staticmethod
    def _read_user_md() -> str:
        path = Path("USER.md")
        if path.exists():
            return path.read_text(encoding="utf-8")
        return "自动化专业研究生，研究方向：具身智能、机器人控制、强化学习。"

    # ── Process single paper ──────────────────────────────────

    async def _process_one(self, p: dict, source: SourceConfig) -> dict:
        arxiv_id = p["arxiv_id"]
        print(f"  🤖 Processing: {arxiv_id} ...")
        return await self.processor.process(
            arxiv_id=arxiv_id,
            title=p.get("title_cn", p["title"]),
            authors=p["authors"],
            abstract=p.get("abstract_cn", p["abstract"]),
            pdf_url=p["pdf_url"],
            date=p["date"],
        )

    def _build_item(self, p: dict, extracted: dict, source: SourceConfig) -> ProcessedItem:
        return ProcessedItem(
            id=f"paper:{p['arxiv_id']}",
            type="paper",
            title=p.get("title_cn", p["title"]),
            url=f"https://arxiv.org/abs/{p['arxiv_id']}",
            source_name=source.name,
            date=p["date"],
            report_md=extracted.get("report_md", ""),
            extracted=ExtractedFields(
                summary=extracted.get("summary", p["abstract"][:200]),
                tags=extracted.get("tags", []),
                topics=extracted.get("topics", []),
                contributions=extracted.get("contributions", []),
                methods=extracted.get("methods", []),
            ),
            raw={
                "arxiv_id": p["arxiv_id"], "authors": p["authors"],
                "pdf_url": p["pdf_url"], "abstract": p["abstract"],
                "reason": p.get("reason", ""),
                "paper_dir": str(self.store.raw_paper_dir(p["arxiv_id"])),
            },
        )

    # ── Venue info ────────────────────────────────────────────

    async def _fetch_venue_info(self) -> dict[str, str]:
        """Query arXiv API for papers accepted to top venues. Returns {arxiv_id: venue_name}."""
        try:
            venues = " OR ".join([
                'cvpr', 'icml', 'neurips', 'iclr', 'eccv', 'iccv',
                'acl', 'emnlp', 'naacl', 'aaai', 'ijcai', 'kdd',
                'icra', 'iros', 'corl', 'rss',
                'siggraph', 'chi', 'www',
            ])
            params = {
                "search_query": venues,
                "sortBy": "submittedDate",
                "sortOrder": "descending",
                "max_results": "200",
            }
            async with httpx.AsyncClient(timeout=httpx.Timeout(30)) as client:
                resp = await client.get(ARXIV_API, params=params)
                if resp.status_code != 200:
                    return {}
                root = ET.fromstring(resp.text)
                ns = {
                    "atom": "http://www.w3.org/2005/Atom",
                    "arxiv": "http://arxiv.org/schemas/atom",
                }
                result = {}
                top = ['CVPR', 'ICML', 'NeurIPS', 'ICLR', 'ECCV', 'ICCV',
                       'ACL', 'EMNLP', 'AAAI', 'KDD', 'ICRA', 'IROS', 'CoRL', 'RSS']
                for entry in root.findall("atom:entry", ns):
                    id_url = entry.find("atom:id", ns)
                    if id_url is None:
                        continue
                    arxiv_id = self._extract_id_from_url(id_url.text or "")
                    if not arxiv_id:
                        continue
                    comment = entry.find("arxiv:comment", ns)
                    if comment is not None and comment.text:
                        ct = comment.text.strip()
                        for v in top:
                            if v.lower() in ct.lower():
                                result[arxiv_id] = v
                                break
                return result
        except Exception:
            return {}

    @staticmethod
    def _clean_abstract(text: str) -> str:
        if not text:
            return ""
        text = re.sub(r'^arXiv:\S+\s+Announce\s+Type:\s*\S*\s*', '', text.strip())
        text = re.sub(r'^\s*Abstract:\s*', '', text).strip()
        return text.strip()
