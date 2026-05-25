
import os
# 使用国内镜像
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
import json
import time
from collections import defaultdict
from huggingface_hub import HfApi



# 从 pipline.js 提取的所有 PipelineType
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

results = {}          # task -> [model_infos]
task_counts = {}      # task -> model_count
errors = []           # tasks that failed

print(f"共 {len(PIPELINE_TYPES)} 个任务，每个最多取 {TOP_N} 个模型\n")

for i, task in enumerate(PIPELINE_TYPES):
    print(f"[{i+1}/{len(PIPELINE_TYPES)}] 正在获取: {task} ...", end=" ", flush=True)
    try:
        models_iter = api.list_models(
            pipeline_tag=task,
            sort="trending_score",
            limit=TOP_N,
        )
        model_ids = []
        for m in models_iter:
            model_ids.append({
                "id": m.id,
                "url": f"https://huggingface.co/{m.id}",
                "author": m.author,
                "downloads": m.downloads,
                "downloads_all_time": m.downloads_all_time,
                "likes": m.likes,
                "trending_score": m.trending_score,
                "library_name": m.library_name,
                "pipeline_tag": m.pipeline_tag,
                "tags": m.tags,
                "gated": m.gated,
                "private": m.private,
                "created_at": m.created_at.isoformat() if m.created_at else None,
                "last_modified": m.last_modified.isoformat() if m.last_modified else None,
                "inference": m.inference,
                "base_models": m.base_models,
            })
            if len(model_ids) >= TOP_N:
                break

        results[task] = model_ids
        task_counts[task] = len(model_ids)
        print(f"获取到 {len(model_ids)} 个模型")
    except Exception as e:
        errors.append({"task": task, "error": str(e)})
        results[task] = []
        task_counts[task] = 0
        print(f"错误: {e}")

    time.sleep(0.3)  # 限速，避免触发 API 限制

# ---- 汇总统计 ----
print("\n" + "=" * 70)
print("统计结果")
print("=" * 70)

modality_stats = defaultdict(lambda: {"tasks": 0, "models": 0, "downloads": 0, "likes": 0, "detail": []})

for task, model_list in results.items():
    mod = MODALITY_MAP.get(task, "unknown")
    modality_stats[mod]["tasks"] += 1
    modality_stats[mod]["models"] += len(model_list)
    modality_stats[mod]["downloads"] += sum(m.get("downloads_all_time") or 0 for m in model_list)
    modality_stats[mod]["likes"] += sum(m.get("likes") or 0 for m in model_list)
    modality_stats[mod]["detail"].append((task, len(model_list)))

# 按模型总数排序
for mod in sorted(modality_stats, key=lambda m: modality_stats[m]["models"], reverse=True):
    s = modality_stats[mod]
    print(f"\n--- {mod.upper()} ({s['tasks']} 个任务, 共 {s['models']} 个模型, "
          f"{s['downloads']:,} 总下载, {s['likes']:,} 总 likes) ---")
    for task_name, count in sorted(s["detail"], key=lambda x: x[1], reverse=True):
        bar = "█" * (count // 20) if count > 0 else ""
        print(f"  {task_name:<40} {count:>5}  {bar}")

total_models = sum(task_counts.values())
total_downloads = sum(m.get("downloads_all_time") or 0 for task_list in results.values() for m in task_list)
total_likes = sum(m.get("likes") or 0 for task_list in results.values() for m in task_list)
print(f"\n总计: {len(PIPELINE_TYPES)} 个任务, {total_models} 个模型（含重复）")
print(f"总下载量: {total_downloads:,}, 总 Likes: {total_likes:,}")

if errors:
    print(f"\n失败任务 ({len(errors)}):")
    for e in errors:
        print(f"  {e['task']}: {e['error']}")

# 保存结果
output = {
    "top_n": TOP_N,
    "results": results,
    "task_counts": task_counts,
    "errors": errors,
}
with open("hug_task_stats.json", "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)
print(f"\n详细结果已保存至 hug_task_stats.json")
