# AI Radar System

## Context

构建 AI 信息雷达：自动从多源爬取→LLM 清洗提取→分层存储→总结分析。

**设计要点**：区分「直取型内容」（网页可直接获取，Crawl4AI 内置 LLM 一步完成爬取+提取）和「下载型内容」（论文需经过mineru解析→再 LLM 总结），充分利用 Crawl4AI 内置 LLM 提取能力。同时建立过滤机制，结合用户画像从海量信息中筛选真正重要的内容。不仅要具备每天自动爬取的能力，还要能生成高质量的 daily digest，支持用户主动查询和定向深入研究。

---

## 核心设计：两种内容获取模式

### 模式 A：直取型内容（Web-native）— 爬取即提取

博客、新闻、帖子、模型、数据集——内容直接通过 URL 获取。**Crawl4AI 内置 LLM 策略完成爬取+结构化提取**。

```
Crawl4AI.arun(url, LLMExtractionStrategy) → result.extracted_content
```

### 模式 B：下载型内容（File-based）— 先解析再总结

论文、项目源码——内容无法直接从网页获取完整信息。必须**先解析→再 LLM 总结**。

```
arXiv RSS → MinerU解析 → LLM 深度总结
```
---

## Input: `sources.json`

```json
[
  {
    "type": "person",
    "name": "Mark Chen",
    "channels": [
      {"platform": "x", "id": "markchen90"},
      {"platform": "github", "id": "markchen90"}
    ],
    "priority": 3
  },
  {
    "type": "org",
    "name": "OpenAI",
    "website": "https://openai.com",
    "channels": [
      {"platform": "rss", "url": "https://openai.com/news/rss.xml"},
      {"platform": "x", "id": "OpenAI"},
      {"platform": "github", "id": "openai"}
    ],
    "priority": 1
  },
  {
    "type": "feed",
    "name": "arXiv CS.AI",
    "channel": {"platform": "rss", "url": "https://rss.arxiv.org/rss/cs.AI"},
    "category": "paper",
    "tags": ["ai"],
    "priority": 3
  },
  {
    "type": "feed",
    "name": "Hugging Face Blog",
    "channel": {"platform": "rss", "url": "https://huggingface.co/blog/feed.xml"},
    "category": "blog",
    "tags": ["llm", "nlp", "cv"],
    "priority": 3
  }
]
```

**priority 说明**：

| priority | 含义 | 示例 |
|----------|------|------|
| 1 | 核心关注，产出高分 | 大公司的技术进展、关键人物的进展 |
| 3 | 重点关注 | 重要研究者、知名技术博客、arXiv |
| 5 | 一般关注 | 次要信源、备选论文源 |
| 7 | 低优先级 | 偶尔有料的小众源 |
| 9 | 仅存档 | 几乎不看，但不想漏掉 |

priority **只影响评分权重**（`score × 1.0/priority`），**不控制爬取频率**。频率由信源类型的天然更新节奏决定。

---

## 各类型爬取流程

### Blog（模式 A — 直取型）

```
feedparser 解析 RSS → 获取文章 URL 列表
  → StateManager 去重（guid/link）
  → Crawl4AI.arun_many(urls, LLMExtractionStrategy)  ← 并发爬取+提取一步完成
     LLM instruction: 提取 summary, tags, mentioned_*
  → result.extracted_content 直接写入 processed/{date}/blogs.json
  → 原始 markdown 写入 raw/sources/{slug}/{date}.md（反幻觉回溯）
  → Crawl4AI 下载文章中图片到 raw/sources/{slug}/images/(以数字命名).jpg
```

### News（模式 A — 直取型，轻量）

```
同 Blog 流程，但 LLM instruction 更简洁：
  → 只提取 summary（一句话）+ tags
  → 不做 mentioned_* 提取（新闻实体噪音大）
```

### Social（模式 A — CSS 提取，零 LLM）

```
Crawl4AI + cookies + scan_full_page
  → 使用 JsonCssExtractionStrategy（CSS 选择器，无 LLM 成本）
  → 提取：tweet_id, author, text, date, metrics
  → 写入 processed/{date}/social.json
```

### Paper（模式 B — 下载型）

```
arXiv RSS → 获取新 paper 列表（id, title, abstract, authors, pdf_url, date）
  → StateManager 去重（arxiv_id）
  1. mineru调用api解析对应的pdf网址，返回md和原始pdf

  2. rename_mineru_images() → 图片短名

  3. LLM 深度提取（从 paper.md 全文）：
     输入：paper.md 全文
     输出：一句话总结 + 贡献 + 引言 + 数据集 + 方法 + 实验
     → processed/{date}/papers.json
```

---

### Model（HuggingFace API + 论文关联）

模型信息主要有三个来源：

```
1. HuggingFace Models API（主动采集）
   → GET https://huggingface.co/api/models?sort=trending&limit=50
   → 按 downloads/likes 筛选有影响力的新模型
   → 爬取模型卡片页（model card）获取详细元数据
   → 频率：每周 2 次（模型发布不频繁）

2. 论文关联（交叉引用）
   → paper 提取时自动记录 used_models
   → 建立 paper↔model 双向关联
```




存入 `processed/{date}/models.json`。

### Dataset（HuggingFace API + 论文提取）

数据集信息主要有两个来源：

```
1. HuggingFace Datasets API（主动采集）
   → GET https://huggingface.co/api/datasets?sort=trending&limit=50
   → 筛选新发布/更新的大型数据集
   → 爬取数据集卡片页获取详细元数据
   → 频率：每周 2 次

2. 论文提取（被动发现）
   → paper 深度提取时自动记录 datasets[{name, url, desc}]
   → 这些已在 paper 的 extracted.datasets 中
   → 独立成条，建立 paper↔dataset 关联
```

存入 `processed/{date}/datasets.json`。

---

## 存储结构

```
data/
  state/
    crawl_state.json
  raw/
    sources/{source_slug}/{YYYY-MM-DD}.md
    papers/{arxiv_id}/
      paper.pdf
      paper.md
      images/1.jpg ...
  processed/{YYYY-MM-DD}/
    papers.json / blogs.json / social.json / projects.json / models.json / datasets.json
  summaries/
    daily/{YYYYMMDD}.md
    topics/{topic-key}.md
```

## 流水线总览

```
sources.json
  │
  ▼
StateManager.is_new(item_id, content_hash)?
  ├─ no → skip
  └─ yes
      │
      ├── 模式 A: 直取型内容 (blog/news/social)
      │   Crawl4AI + 提取策略 → extracted_content (结构化 JSON)
      │     ├─ blog: LLMExtractionStrategy → processed/{date}/blogs.json
      │     ├─ news: LLMExtractionStrategy (轻量) → processed/{date}/news.json
      │     └─ social: JsonCssExtractionStrategy → processed/{date}/social.json
      │   → raw markdown + 图片存档

      │
      ├── 模式 B: 下载型内容 (paper)
      │   arXiv RSS → MinerU解析
      │     → LLM 深度提取 → processed/{date}/papers.json
```

---

## 内容分级过滤策略

提取不等于保留。每天爬取可能 100+ 条，只有真正值得看的才进入 daily digest。**四级过滤**逐层筛选。

### 过滤流水线

```
所有新 item（提取后）
  │
  ▼
第1层：质量过滤
  ├─ summary 为空或字数 < 5 → DISCARD（LLM 提取失败）
  ├─ 内容与 tags 不匹配（LLM 幻觉） → DISCARD
  └─ 通过 ↓
  │
  ▼
第2层：去重+相似合并
  ├─ 与已存 item 标题相似度 > 0.85 → MERGE（同一事件多源报道）
  ├─ 与已存 item URL 完全相同 → DISCARD
  └─ 通过 ↓
  │
  ▼
第3层：重要性评分
  计算 score = priority_factor × freshness × engagement × type_weight
  │
  ├─ score ≥ 6.0 → TIER 1: 头条（daily digest 顶部 + 推送候选）
  ├─ score ≥ 3.0 → TIER 2: 摘要（daily digest 列表中）
  ├─ score ≥ 1.0 → TIER 3: 存档（processed JSON 中有，不出现在 digest）
  └─ score < 1.0 → TIER 4: 丢弃（不存档，仅记录 seen_ids 防重复爬取）
  │
  ▼
第4层：容量控制
  ├─ daily digest 最多 30 条
  ├─ TIER 1 强制进入，TIER 2 按 score 排序截断
  └─ 超过 30 条时，TIER 2 最低分的溢出到 TIER 3（仅存档）
```

### 评分公式

```
score = priority_factor × freshness × engagement × type_weight
```

| 因子 | 计算方式 | 说明 |
|------|---------|------|
| priority_factor | `1.0 / source_priority` | priority=1→1.0, 3→0.33, 5→0.2, 7→0.14, 9→0.11 |
| freshness | `max(0.1, 1.0 - days_since_pub/30)` | 今天=1.0, 3天=0.9, 7天=0.77, 30天=0.1 |
| engagement | 社交: `min((likes+reposts×2+replies×1.5)/500, 3.0)`; 论文: `1.0 + (0.1 × 作者h指数估算)`; 其他: 1.0 |
| type_weight | paper=1.5, model=1.4, project=1.2, dataset=1.1, blog=1.0, news=0.8, social=0.5 |

---


## Cron

Cron 每轮遍历 sources.json，检查每个源是否到了该爬的时间：

| 信源类型 | 最小间隔 | 理由 |
|---------|---------|------|
| 新闻 RSS | 6h | AI 新闻无需实时，每天 2 次足够 |
| X.com 社交 | 8h | 社交动态一天 2-3 次即可 |
| RSS/博客 | 12h | 博客更新不频繁，一天看两次 |
| arXiv | 每天 1 次（UTC 01:00 后） | 每天只更新一批 |
| GitHub | 每天 1 次 | releases/commits 低频 |
| HuggingFace API | 每周 2 次 | 新模型/数据集发布不频繁 |
| 官网页面 | 每周 2 次 | 几乎不变 |
| 自动发现的新实体 | 立即爬一次，之后归入对应类型频率 | 及时收录 |

**优先级（priority）不再控制频率**，只影响评分权重。priority=1 的信源产出内容评分更高，更容易进入 TIER 1，但这和爬多少次无关——arXiv 一天爬一次就够了，爬再多也是同样的内容。

| 任务 | 频率 | 内容 |
|------|------|------|
| radar-crawl | 每 4h 触发 | 遍历所有源，达到间隔的才实际爬取 |
| radar-digest | 每天 23:00 | 汇总当日 TIER 1+2，生成 daily/{date}.md |

---
## 深入研究
用户可以说明想要深入研究的 topic，系统会自动搜索以往的并进行总结分析，生成 topics/{topic-key}.md 供用户阅读。

