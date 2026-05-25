"""MinerU output post-processing: rename SHA256 image filenames to short names."""

import re
import os
import shutil
from pathlib import Path

# Pattern: ![](images/64hex.jpg) or ![alt](images/64hex.jpg)
IMG_REF_PATTERN = re.compile(
    r'!\[([^\]]*)\]\(images/([0-9a-f]{64}\.\w+)\)'
)


def rename_mineru_images(output_dir: str, keep_originals: bool = False) -> dict:
    """
    Rename MinerU's SHA256-hash image filenames to short sequential names (img_01, img_02, ...)
    and update all references in the corresponding markdown file.

    Args:
        output_dir: path to mineru output directory (contains .md + images/)
        keep_originals: if True, copy instead of rename (keeps old files)

    Returns:
        dict with keys: md_file, renamed_count, mapping {old_name: new_name}

    Before:  images/ae8db1e08b8c040ff987e2a968cc0d62896bd300d8aad193323bb8ddf9b2dfa2.jpg
    After:   images/1.jpg
    """
    root = Path(output_dir)
    img_dir = root / "images"
    if not img_dir.is_dir():
        raise FileNotFoundError(f"images/ not found in {output_dir}")

    # Find the markdown file
    md_files = list(root.glob("*.md"))
    if not md_files:
        raise FileNotFoundError(f"No .md file found in {output_dir}")
    md_path = md_files[0]

    # Build old → new name mapping (sorted by old name for determinism)
    old_images = sorted(img_dir.iterdir())
    ext = old_images[0].suffix if old_images else ".jpg"
    mapping = {}
    for i, img_path in enumerate(old_images, 1):
        new_name = f"{i}{ext}"
        mapping[img_path.name] = new_name

    # Rename files
    for old_name, new_name in mapping.items():
        old_path = img_dir / old_name
        new_path = img_dir / new_name
        if keep_originals:
            shutil.copy2(old_path, new_path)
        else:
            old_path.rename(new_path)

    # Update markdown references
    content = md_path.read_text(encoding="utf-8")
    updated = content
    for old_name, new_name in mapping.items():
        # Replace both with and without alt text
        updated = updated.replace(f"images/{old_name}", f"images/{new_name}")

    md_path.write_text(updated, encoding="utf-8")

    return {
        "md_file": str(md_path),
        "renamed_count": len(mapping),
        "mapping": mapping,
    }
