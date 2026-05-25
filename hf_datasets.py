
import os
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
import json
import time
from collections import defaultdict
from huggingface_hub import HfApi




PIPELINE_TYPES = [
    # nlp
    "text-classification", "token-classification", "table-question-answering",
    "question-answering", "zero-shot-classification", "translation",
    "summarization", "feature-extraction", "text-generation", "fill-mask",
    "sentence-similarity", "table-to-text", "multiple-choice", "text-ranking",
    "text-retrieval",
    # audio
    "text-to-speech", "text-to-audio", "automatic-speech-recognition",
    "audio-to-audio", "audio-classification", "voice-activity-detection",
    # cv
    "depth-estimation", "image-classification", "object-detection",
    "image-segmentation", "text-to-image", "image-to-text", "image-to-image",
    "image-to-video", "unconditional-image-generation", "video-classification",
    "text-to-video", "zero-shot-image-classification", "mask-generation",
    "zero-shot-object-detection", "text-to-3d", "image-to-3d",
    "image-feature-extraction", "keypoint-detection", "video-to-video",
    # multimodal
    "audio-text-to-text", "image-text-to-text", "image-text-to-image",
    "image-text-to-video", "visual-question-answering",
    "document-question-answering", "video-text-to-text",
    "visual-document-retrieval", "any-to-any",
    # tabular
    "tabular-classification", "tabular-regression", "tabular-to-text",
    "time-series-forecasting",
    # rl
    "reinforcement-learning", "robotics",
    # other
    "graph-ml", "other",
]

MODALITY_MAP = {
    "text-classification": "nlp", "token-classification": "nlp",
    "table-question-answering": "nlp", "question-answering": "nlp",
    "zero-shot-classification": "nlp", "translation": "nlp",
    "summarization": "nlp", "feature-extraction": "nlp",
    "text-generation": "nlp", "fill-mask": "nlp",
    "sentence-similarity": "nlp", "table-to-text": "nlp",
    "multiple-choice": "nlp", "text-ranking": "nlp", "text-retrieval": "nlp",
    "text-to-speech": "audio", "text-to-audio": "audio",
    "automatic-speech-recognition": "audio", "audio-to-audio": "audio",
    "audio-classification": "audio", "voice-activity-detection": "audio",
    "depth-estimation": "cv", "image-classification": "cv",
    "object-detection": "cv", "image-segmentation": "cv",
    "text-to-image": "cv", "image-to-text": "cv", "image-to-image": "cv",
    "image-to-video": "cv", "unconditional-image-generation": "cv",
    "video-classification": "cv", "text-to-video": "cv",
    "zero-shot-image-classification": "cv", "mask-generation": "cv",
    "zero-shot-object-detection": "cv", "text-to-3d": "cv",
    "image-to-3d": "cv", "image-feature-extraction": "cv",
    "keypoint-detection": "cv", "video-to-video": "cv",
    "audio-text-to-text": "multimodal", "image-text-to-text": "multimodal",
    "image-text-to-image": "multimodal", "image-text-to-video": "multimodal",
    "visual-question-answering": "multimodal",
    "document-question-answering": "multimodal",
    "video-text-to-text": "multimodal", "visual-document-retrieval": "multimodal",
    "any-to-any": "multimodal",
    "tabular-classification": "tabular", "tabular-regression": "tabular",
    "tabular-to-text": "tabular", "time-series-forecasting": "tabular",
    "reinforcement-learning": "rl", "robotics": "rl",
    "graph-ml": "other", "other": "other",
}

TOP_N = 1000
api = HfApi()

results = {}          # task -> [dataset_infos]
task_counts = {}      # task -> dataset_count
errors = []           # tasks that failed

print(f"共 {len(PIPELINE_TYPES)} 个任务，每个最多取 {TOP_N} 个数据集\n")

for i, task in enumerate(PIPELINE_TYPES):
    print(f"[{i+1}/{len(PIPELINE_TYPES)}] 正在获取: {task} ...", end=" ", flush=True)
    try:
        datasets_iter = api.list_datasets(
            filter=f"task_categories:{task}",
            sort="trending_score",
            limit=TOP_N,
        )
        dataset_list = []
        for d in datasets_iter:
            dataset_list.append({
                "id": d.id,
                "url": f"https://huggingface.co/datasets/{d.id}",
                "author": d.author,
                "description": d.description,
                "citation": d.citation,
                "downloads": d.downloads,
                "downloads_all_time": d.downloads_all_time,
                "likes": d.likes,
                "trending_score": d.trending_score,
                "tags": d.tags,
                "gated": d.gated,
                "private": d.private,
                "created_at": d.created_at.isoformat() if d.created_at else None,
                "last_modified": d.last_modified.isoformat() if d.last_modified else None,
                "paperswithcode_id": d.paperswithcode_id,
            })
            if len(dataset_list) >= TOP_N:
                break

        results[task] = dataset_list
        task_counts[task] = len(dataset_list)
        print(f"获取到 {len(dataset_list)} 个数据集")
    except Exception as e:
        errors.append({"task": task, "error": str(e)})
        results[task] = []
        task_counts[task] = 0
        print(f"错误: {type(e).__name__}: {e}")

    time.sleep(0.5)  # 限速

# ---- 汇总统计 ----
print("\n" + "=" * 70)
print("统计结果")
print("=" * 70)

modality_stats = defaultdict(lambda: {"tasks": 0, "datasets": 0, "downloads": 0, "likes": 0, "detail": []})

for task, ds_list in results.items():
    mod = MODALITY_MAP.get(task, "unknown")
    modality_stats[mod]["tasks"] += 1
    modality_stats[mod]["datasets"] += len(ds_list)
    modality_stats[mod]["downloads"] += sum(d.get("downloads_all_time") or 0 for d in ds_list)
    modality_stats[mod]["likes"] += sum(d.get("likes") or 0 for d in ds_list)
    modality_stats[mod]["detail"].append((task, len(ds_list)))

for mod in sorted(modality_stats, key=lambda m: modality_stats[m]["datasets"], reverse=True):
    s = modality_stats[mod]
    print(f"\n--- {mod.upper()} ({s['tasks']} 个任务, 共 {s['datasets']} 个数据集, "
          f"{s['downloads']:,} 总下载, {s['likes']:,} 总 likes) ---")
    for task_name, count in sorted(s["detail"], key=lambda x: x[1], reverse=True):
        bar = "█" * (count // 20) if count > 0 else ""
        print(f"  {task_name:<40} {count:>5}  {bar}")

total_datasets = sum(task_counts.values())
total_downloads = sum(d.get("downloads_all_time") or 0 for task_list in results.values() for d in task_list)
total_likes = sum(d.get("likes") or 0 for task_list in results.values() for d in task_list)
print(f"\n总计: {len(PIPELINE_TYPES)} 个任务, {total_datasets} 个数据集（含重复）")
print(f"总下载量: {total_downloads:,}, 总 Likes: {total_likes:,}")

if errors:
    print(f"\n失败任务 ({len(errors)}):")
    for e in errors:
        print(f"  {e['task']}: {e['error']}")

output = {
    "top_n": TOP_N,
    "results": results,
    "task_counts": task_counts,
    "errors": errors,
}
with open("hug_dataset_stats.json", "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)
print(f"\n详细结果已保存至 hug_dataset_stats.json")
