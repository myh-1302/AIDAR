import json, os, time, urllib.error, urllib.parse, urllib.request
from modelscope.utils.constant import Tasks

TOKEN = os.environ.get("MODELSCOPE_TOKEN", "")
PAGE_SIZE = 50
MAX_PAGE = 60
BASE = "https://modelscope.cn/openapi/v1/models"
OUTPUT = "modelscope_all.json"
SEEN = "modelscope_seen.json"

TASKS = sorted(
    {
        getattr(Tasks, a)
        for a in dir(Tasks)
        if not a.startswith("_") and isinstance(getattr(Tasks, a), str)
    }
)


def req(url):
    r = urllib.request.Request(url)
    r.add_header("User-Agent", "Mozilla/5.0")
    if TOKEN:
        r.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(r, timeout=30) as resp:
        return json.load(resp)


def flat(m):
    return {
        "id": m["id"],
        "url": f'https://www.modelscope.cn/models/{m["id"]}',
        "display_name": m.get("display_name"),
        "description": m.get("description"),
        "downloads": m["downloads"],
        "likes": m["likes"],
        "license": m.get("license"),
        "tasks": m["tasks"],
        "tags": m.get("tags", []),
        "last_modified": m["last_modified"],
        "created_at": m["created_at"],
        "params": m["params"],
        "file_size": m["file_size"],
    }


def load_state():
    models, seen = [], set()
    try:
        with open(OUTPUT) as f:
            models = json.load(f)
        with open(SEEN) as f:
            seen = set(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return models, seen


def save(models, seen):
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(models, f, indent=2, ensure_ascii=False)
    with open(SEEN, "w", encoding="utf-8") as f:
        json.dump(sorted(seen), f)


def crawl(sort="default", task=None):
    models, seen = load_state()
    for page in range(1, MAX_PAGE + 1):
        params = {"page_number": page, "page_size": PAGE_SIZE, "sort": sort}
        if task:
            params["filter.task"] = task
        url = f"{BASE}?{urllib.parse.urlencode(params)}"

        try:
            data = req(url)
        except urllib.error.HTTPError as e:
            print(f"  HTTP {e.code}, skip")
            break
        except Exception as e:
            print(f"  Error: {e}")
            break

        new = 0
        for m in data["data"]["models"]:
            if m["id"] not in seen:
                seen.add(m["id"])
                models.append(flat(m))
                new += 1

        label = f"task={task}" if task else f"sort={sort}"
        print(f"  [{label}] page {page}: {len(data['data']['models'])} rows, {new} new, total={len(models)}", flush=True)
        save(models, seen)

        if len(data["data"]["models"]) < PAGE_SIZE:
            break
        time.sleep(0.15)
    return models


# ── 按任务爬 ──
print(f"Tasks: {len(TASKS)}")
for i, task in enumerate(TASKS):
    print(f"\n[{i+1}/{len(TASKS)}] task={task}")
    crawl(sort="last_modified", task=task)

print(f"\nDone: {OUTPUT}")
