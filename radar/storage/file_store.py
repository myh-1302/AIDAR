"""Atomic file I/O for raw, processed, and summaries data."""

import json
import os
from contextlib import suppress
from datetime import date
from pathlib import Path
from typing import Any


class FileStore:
    """Handles reading/writing processed JSON, raw markdown, and summaries."""

    def __init__(self, base_dir: str | Path = "data/radar"):
        self.base = Path(base_dir)
        self.raw_dir = self.base / "raw"
        self.processed_dir = self.base / "processed"
        self.summaries_dir = self.base / "summaries"
        self.state_dir = self.base / "state"

    def ensure_dirs(self) -> None:
        for d in [self.raw_dir, self.processed_dir, self.summaries_dir, self.state_dir]:
            d.mkdir(parents=True, exist_ok=True)

    # ── processed JSON ──────────────────────────────────────

    def processed_date_dir(self, d: str | date) -> Path:
        d_str = d if isinstance(d, str) else d.isoformat()
        return self.processed_dir / d_str

    def read_processed(self, d: str | date, item_type: str) -> list[dict]:
        """Read items of a given type for a date. Returns empty list if missing."""
        path = self.processed_date_dir(d) / f"{item_type}.json"
        if not path.exists():
            return []
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []

    def write_processed(self, d: str | date, item_type: str, items: list[dict]) -> None:
        """Atomically write processed items of a given type for a date."""
        dir_path = self.processed_date_dir(d)
        dir_path.mkdir(parents=True, exist_ok=True)
        path = dir_path / f"{item_type}.json"
        self._atomic_write(path, json.dumps(items, ensure_ascii=False, indent=2))

    def read_all_processed(self, days: int = 30) -> dict[str, list[dict]]:
        """Read all processed items from the last N days, keyed by type."""
        result: dict[str, list[dict]] = {}
        if not self.processed_dir.exists():
            return result
        cutoff = date.today()
        for d_dir in sorted(self.processed_dir.iterdir(), reverse=True):
            if not d_dir.is_dir():
                continue
            try:
                d = date.fromisoformat(d_dir.name)
            except ValueError:
                continue
            if (cutoff - d).days > days:
                continue
            for f in d_dir.glob("*.json"):
                item_type = f.stem
                items = json.loads(f.read_text(encoding="utf-8"))
                result.setdefault(item_type, []).extend(items)
        return result

    # ── raw markdown ────────────────────────────────────────

    def write_raw_md(self, source_slug: str, d: str | date, content: str) -> Path:
        path = self.raw_dir / "sources" / source_slug / f"{d}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def raw_images_dir(self, source_slug: str) -> Path:
        p = self.raw_dir / "sources" / source_slug / "images"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def raw_paper_dir(self, arxiv_id: str) -> Path:
        p = self.raw_dir / "papers" / arxiv_id
        p.mkdir(parents=True, exist_ok=True)
        return p

    # ── summaries ───────────────────────────────────────────

    def write_daily_digest(self, d: str | date, content: str) -> Path:
        d_str = d if isinstance(d, str) else d.isoformat()
        path = self.summaries_dir / "daily" / f"{d_str}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def read_daily_digest(self, d: str | date) -> str | None:
        d_str = d if isinstance(d, str) else d.isoformat()
        path = self.summaries_dir / "daily" / f"{d_str}.md"
        if path.exists():
            return path.read_text(encoding="utf-8")
        return None

    def write_topic_summary(self, topic_key: str, content: str) -> Path:
        path = self.summaries_dir / "topics" / f"{topic_key}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def list_topics(self) -> list[Path]:
        topics_dir = self.summaries_dir / "topics"
        if not topics_dir.exists():
            return []
        return sorted(topics_dir.glob("*.md"))

    # ── state ───────────────────────────────────────────────

    def read_state(self, name: str) -> dict:
        path = self.state_dir / f"{name}.json"
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def write_state(self, name: str, data: dict) -> None:
        path = self.state_dir / f"{name}.json"
        self._atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2))

    # ── utility ─────────────────────────────────────────────

    @staticmethod
    def _atomic_write(path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(content)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
            with suppress(PermissionError):
                fd = os.open(str(path.parent), os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise

    # ── convenience ─────────────────────────────────────────

    def today_str(self) -> str:
        return date.today().isoformat()
