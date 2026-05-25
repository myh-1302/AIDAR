#!/usr/bin/env python3
"""Test MinerU batch API with two papers."""
import asyncio, os, zipfile, io, json
from pathlib import Path
from dotenv import load_dotenv
import httpx

load_dotenv()

TOKEN = os.getenv("MINERU_API_KEY", "")
API = "https://mineru.net/api/v4"
HEADERS = {"Content-Type": "application/json", "Authorization": f"Bearer {TOKEN}"}

PAPERS = [
    {"id": "2402.13442", "url": "https://arxiv.org/pdf/2402.13442"},
    {"id": "2306.03514", "url": "https://arxiv.org/pdf/2306.03514"},
]
OUT = Path("data/radar/raw/papers")


async def main():
    async with httpx.AsyncClient(timeout=httpx.Timeout(120)) as client:
        # 1) Submit batch
        files = [{"url": p["url"], "data_id": p["id"]} for p in PAPERS]
        print(f"📤 Submitting {len(files)} papers...")
        resp = await client.post(f"{API}/extract/task/batch", headers=HEADERS, json={"files": files, "model_version": "vlm"})
        data = resp.json()
        print(json.dumps(data, indent=2, ensure_ascii=False)[:500])
        if data["code"] != 0:
            print(f"Error: {data.get('msg')}")
            return
        batch_id = data["data"]["batch_id"]
        print(f"batch_id: {batch_id}")

        # 2) Poll all concurrently
        async def poll_one(arxiv_id: str) -> tuple[str, str | None]:
            url = f"{API}/extract-results/batch/{batch_id}?data_id={arxiv_id}"
            for i in range(60):
                await asyncio.sleep(5)
                r = await client.get(url, headers=HEADERS)
                d = r.json()
                if d.get("code") != 0:
                    continue
                # Response may be array or single object
                result = d.get("data", {}).get("extract_result", {})
                if isinstance(result, list):
                    result = result[0] if result else {}
                state = result.get("state", "")
                progress = result.get("extract_progress", {})
                if progress:
                    pct = f"{progress.get('extracted_pages', 0)}/{progress.get('total_pages', '?')} pages"
                else:
                    pct = ""
                if i % 6 == 0:
                    print(f"  {arxiv_id}: {state} {pct}")
                if state == "done":
                    return (arxiv_id, result.get("full_zip_url", ""))
                elif state == "failed":
                    print(f"  ⚠️ {arxiv_id}: {result.get('err_msg', '')}")
                    return (arxiv_id, None)
            return (arxiv_id, None)

        tasks = [poll_one(p["id"]) for p in PAPERS]
        results = await asyncio.gather(*tasks)

        # 3) Download ZIPs + post-process
        for arxiv_id, zip_url in results:
            if not zip_url:
                print(f"  ⚠️ {arxiv_id}: no zip_url")
                continue
            print(f"📥 {arxiv_id}: downloading...")
            resp = await client.get(zip_url)
            if resp.status_code != 200:
                print(f"  ⚠️ Download failed: {resp.status_code}")
                continue
            paper_dir = OUT / arxiv_id
            paper_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                zf.extractall(paper_dir)

            # ── Post-process ──
            # a) Rename full.md → paper.md
            full_md = paper_dir / "full.md"
            paper_md = paper_dir / "paper.md"
            if full_md.exists() and not paper_md.exists():
                full_md.rename(paper_md)

            # b) Rename images: SHA256.jpg → 1.jpg, 2.jpg ...
            images_dir = paper_dir / "images"
            if images_dir.is_dir():
                imgs = sorted(p for p in images_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"})
                if imgs:
                    renames = {}
                    for i, img in enumerate(imgs, start=1):
                        new = images_dir / f"{i}{img.suffix.lower()}"
                        renames[img.name] = new.name
                        img.rename(new)
                    # Update md references
                    if paper_md.exists():
                        content = paper_md.read_text()
                        for old, new in renames.items():
                            content = content.replace(f"images/{old}", f"images/{new}")
                        paper_md.write_text(content)
                    print(f"    Renamed {len(imgs)} images: 1-{len(imgs)}")

            # c) Keep origin PDF as paper.pdf if not already there
            for origin_pdf in paper_dir.glob("*_origin.pdf"):
                target = paper_dir / "paper.pdf"
                if not target.exists():
                    origin_pdf.rename(target)
                else:
                    origin_pdf.unlink()

            # d) Delete large unnecessary files
            for pattern in ["*_content_list*.json", "*_model.json", "layout.json"]:
                for f in paper_dir.glob(pattern):
                    f.unlink()

            # Show result
            print(f"  ✅ {arxiv_id}:")
            for f in sorted(paper_dir.rglob("*")):
                if f.is_file():
                    size = f.stat().st_size
                    print(f"    {f.relative_to(paper_dir)} ({size:,} bytes)")

        print("\n✅ Done")

asyncio.run(main())
