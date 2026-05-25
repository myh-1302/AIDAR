"""Paper processor: MinerU API batch (URL mode) → parallel LLM extract → assemble report."""

from __future__ import annotations

import asyncio
import json
import os
import re
import zipfile
import io
from pathlib import Path
from typing import TYPE_CHECKING

import httpx

from radar.processors.llm_client import LLMClient

if TYPE_CHECKING:
    from radar.storage.file_store import FileStore

MINERU_API = "https://mineru.net/api/v4"


class PaperProcessor:
    """Process papers: MinerU batch → rename images → LLM extract sections → assemble."""

    def __init__(self, store: FileStore, llm: LLMClient):
        self.store = store
        self.llm = llm

    # ── Batch MinerU (URL mode, no download needed) ──────────

    async def mineru_batch(self, papers: list[dict]) -> list[dict]:
        """Submit papers to MinerU API individually (batch API has caching issues).

        MinerU downloads the PDF from arXiv URL, parses it, and returns a ZIP
        containing markdown + images + original PDF.
        """
        token = os.environ.get("MINERU_TOKEN") or os.environ.get("MINERU_API_KEY", "")
        if not token:
            print("  ⚠️ No MinerU token")
            return papers

        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
        valid = [p for p in papers if p.get("pdf_url")]
        if not valid:
            return papers

        print(f"  📤 MinerU: submitting {len(valid)} papers individually...")

        async with httpx.AsyncClient(timeout=httpx.Timeout(60)) as client:

            async def process_one(p: dict) -> dict:
                arxiv_id = p["arxiv_id"]
                try:
                    # Submit single
                    resp = await client.post(
                        f"{MINERU_API}/extract/task/batch",
                        headers=headers,
                        json={"files": [{"url": p["pdf_url"], "data_id": arxiv_id}],
                              "model_version": "pipeline", "no_cache": True,
                              "enable_table": False, "enable_formula": True, "language": "en", "model_version": "vlm"},
                    )
                    data = resp.json()
                    if data.get("code") != 0:
                        print(f"    ⚠️ {arxiv_id}: {data.get('msg', '')}")
                        return p
                    batch_id = data["data"]["batch_id"]

                    # Poll
                    poll_url = f"{MINERU_API}/extract-results/batch/{batch_id}?data_id={arxiv_id}"
                    for _ in range(60):
                        await asyncio.sleep(5)
                        r = await client.get(poll_url, headers=headers)
                        d = r.json()
                        result = d.get("data", {}).get("extract_result", {})
                        if isinstance(result, list):
                            result = result[0] if result else {}
                        state = result.get("state", "")
                        if state == "done":
                            zip_url = result.get("full_zip_url", "")
                            if zip_url:
                                dir_path = await self._download_zip(client, zip_url, arxiv_id)
                                if dir_path:
                                    p["_parsed_dir"] = str(dir_path)
                                    print(f"    ✅ {arxiv_id}")
                            break
                        elif state == "failed":
                            print(f"    ⚠️ {arxiv_id}: {result.get('err_msg', 'failed')}")
                            break
                except Exception as e:
                    print(f"    ⚠️ {arxiv_id}: {e}")
                return p

            tasks = [process_one(p) for p in valid]
            results = await asyncio.gather(*tasks)

        return papers

    async def _download_zip(self, client: httpx.AsyncClient, zip_url: str, arxiv_id: str) -> Path | None:
        """Download result ZIP, extract, post-process (rename, delete junk)."""
        paper_dir = self.store.raw_paper_dir(arxiv_id)
        paper_dir.mkdir(parents=True, exist_ok=True)

        resp = await client.get(zip_url, timeout=httpx.Timeout(120))
        if resp.status_code != 200:
            return None

        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            zf.extractall(paper_dir)

        # Post-process: rename full.md → paper.md, clean images, delete junk
        self._post_process_zip(paper_dir)
        return paper_dir

    @staticmethod
    def _post_process_zip(paper_dir: Path) -> None:
        """Clean MinerU ZIP output: rename md, rename images, keep PDF, delete json."""
        # a) full.md → paper.md
        full_md = paper_dir / "full.md"
        paper_md = paper_dir / "paper.md"
        if full_md.exists() and not paper_md.exists():
            full_md.rename(paper_md)

        # b) Keep origin PDF as paper.pdf
        for origin_pdf in paper_dir.glob("*_origin.pdf"):
            target = paper_dir / "paper.pdf"
            if not target.exists():
                origin_pdf.rename(target)
            else:
                origin_pdf.unlink()

        # c) Delete large unnecessary files
        for pattern in ["*_content_list*.json", "*_model.json", "layout.json"]:
            for f in paper_dir.glob(pattern):
                f.unlink()

        # d) Rename images (SHA256 → 1.jpg, 2.jpg ...) and update md refs
        images_dir = paper_dir / "images"
        if not images_dir.is_dir():
            return

        imgs = sorted(p for p in images_dir.iterdir()
                      if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"})
        if not imgs:
            return

        renames = {}
        for i, img in enumerate(imgs, start=1):
            new_name = f"{i}{img.suffix.lower()}"
            if img.name != new_name:
                renames[img.name] = new_name
                img.rename(images_dir / new_name)

        if paper_md.exists():
            content = paper_md.read_text()
            for old, new in renames.items():
                content = content.replace(f"images/{old}", f"images/{new}")
            # Escape stray # that MinerU formula output leaves mid-line (e.g. pushforward #p0)
            content = re.sub(r'(?<=[^\n])#(?=[a-zA-Z0-9])', r'\\#', content)
            paper_md.write_text(content)

    # ── Single paper process ─────────────────────────────────

    async def process(self, arxiv_id: str, title: str, authors: str,
                      abstract: str, pdf_url: str, date: str) -> dict:
        paper_dir = self.store.raw_paper_dir(arxiv_id)
        md_path = self._find_md(paper_dir)

        if not md_path:
            return self._empty(abstract)

        # Read markdown
        md_content = md_path.read_text(encoding="utf-8")[:20000]
        if len(md_content.strip()) < 100:
            return self._empty(abstract)

        # LLM extract → JSON with all sections + metadata
        sections = await self._llm_extract_sections(md_content)
        if not sections:
            return self._empty(abstract)

        # Assemble final markdown report from JSON fields
        report_md = self._assemble_report(title, authors, date, abstract, arxiv_id, sections)

        return {
            "report_md": report_md,
            "summary": sections.get("one_liner", abstract[:200]),
            "tags": sections.get("tags", []),
            "topics": [sections.get("topic", "")] if sections.get("topic") else [],
            "contributions": sections.get("contributions", []),
            "methods": sections.get("methods", []),
        }

    # ── LLM ──────────────────────────────────────────────────

    async def _llm_extract_sections(self, md_content: str) -> dict:
        """Single LLM call: returns JSON with all report sections + metadata."""
        from radar.processors.prompts import paper_sections_prompt
        try:
            result = await asyncio.wait_for(
                self.llm.extract_json(
                    prompt=paper_sections_prompt(),
                    text=md_content,
                    max_tokens=8000,
                ),
                timeout=180,
            )
            if isinstance(result, dict) and result.get("one_liner"):
                return result
        except Exception:
            pass
        return {}

    # ── Report assembly ─────────────────────────────────────

    @staticmethod
    def _assemble_report(title: str, authors: str, date: str, abstract: str,
                         arxiv_id: str, sections: dict) -> str:
        """Build final markdown report from JSON sections."""
        lines = [
            f"# {title}",
            "",
            f"**作者**: {authors}",
            f"**日期**: {date}",
            f"**arXiv**: [{arxiv_id}](https://arxiv.org/abs/{arxiv_id})",
            "",
            f"## 摘要",
            abstract,
            "",
            f"## 一句话总结",
            sections.get("one_liner", ""),
            "",
            f"## 核心贡献",
        ]
        for c in sections.get("contributions", []):
            lines.append(f"- {c}")

        ds = sections.get("dataset_and_setup", "")
        if ds:
            lines.extend(["", f"## 数据集与实验设置", ds])

        method = sections.get("method", "")
        if method:
            lines.extend(["", f"## 方法", method])

        exp = sections.get("experiments", "")
        if exp:
            lines.extend(["", f"## 实验", exp])

        return "\n".join(lines)

    # ── Helpers ──────────────────────────────────────────────

    @staticmethod
    def _find_md(paper_dir: Path) -> Path | None:
        for p in sorted(paper_dir.rglob("*.md"), key=lambda x: -x.stat().st_size):
            return p
        return None

    @staticmethod
    def _empty(abstract: str) -> dict:
        return {"report_md": "", "summary": abstract[:200], "tags": [], "topics": [],
                "contributions": [], "methods": [], "experiments": [], "datasets": []}
