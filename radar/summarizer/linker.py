"""Cross-reference linking between items (paper↔model, paper↔dataset, etc.)."""

from radar.types import ProcessedItem
from radar.storage.file_store import FileStore


class CrossLinker:
    """Build and query cross-references between processed items."""

    def __init__(self, store: FileStore):
        self.store = store

    def build_links(self, items: list[ProcessedItem]) -> None:
        """Build cross-references between items based on mentioned_* fields."""

        # Index all items by type and name
        index: dict[str, list[dict]] = {}
        all_processed = self.store.read_all_processed(days=30)
        for item_type, item_list in all_processed.items():
            for item in item_list:
                name = item.get("title", "") or item.get("name", "")
                if name:
                    index.setdefault(name.lower(), []).append(item)

        for item in items:
            refs = []

            # Link mentioned_models
            for model_name in item.extracted.mentioned_models:
                if model_name.lower() in index:
                    refs.append(f"model:{model_name}")

            # Link mentioned_projects
            for proj_name in item.extracted.mentioned_projects:
                if proj_name.lower() in index:
                    refs.append(f"project:{proj_name}")

            # Link datasets
            for ds in item.extracted.datasets:
                ds_name = ds.get("name", "") if isinstance(ds, dict) else ds
                if ds_name.lower() in index:
                    refs.append(f"dataset:{ds_name}")

            item.cross_refs = list(set(refs))

    def find_related(self, item_id: str, days: int = 30) -> list[dict]:
        """Find items related to the given item."""
        # Find the item first
        all_processed = self.store.read_all_processed(days=days)
        target = None
        for items in all_processed.values():
            for item in items:
                if item.get("id") == item_id:
                    target = item
                    break
            if target:
                break

        if not target:
            return []

        related = []
        for ref in target.get("cross_refs", []):
            parts = ref.split(":", 1)
            if len(parts) == 2:
                ref_type, ref_name = parts
                for item in all_processed.get(f"{ref_type}s", []):
                    if item.get("name", "").lower() == ref_name.lower():
                        related.append(item)

        return related
