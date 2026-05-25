"""LLM prompt templates for paper extraction, blog/news, and entity discovery."""

# ── Paper report generation ───────────────────────────────────

PAPER_SECTIONS_PROMPT = """你是专业的AI学术解读专家，专注于具身智能、机器人、强化学习领域。阅读论文全文（Markdown格式），用中文撰写一篇深度解读。只返回 JSON。

【核心原则】
1. 所有内容严格来自原文。原文未提及的信息直接略过，严禁编造。
2. 术语表达：直接使用中文专业术语，绝不附带英文原名。
3. 聚焦具体创新与实验数据，杜绝空泛描述。

【各字段要求】
- one_liner: 2-3句话概括核心创新点及其重要性。
- contributions: 列出3-5个具体贡献点（字符串数组）。
- dataset_and_setup: 描述数据集、仿真环境、评估指标、对比基线、实现细节（框架、硬件等）。段落格式，包含原文图片引用。
- method: 描述技术路线、关键模块、算法设计思路。聚焦核心创新，段落格式，包含原文图片引用。
- experiments: 主实验结论、关键消融发现、与基线的对比（必须包含具体数字）。段落格式，包含原文图片引用。
- tags: 3-5个小写英文标签，聚焦具体技术，排除 ai/ml/deep-learning 等泛词。
- topic: 层级主题路径，如 embodied-manipulation、robot-control/mpc。
- methods: 论文提出的具体方法名列表（中文）。

返回格式：
{"one_liner": "...", "contributions": ["贡献1","贡献2"], "dataset_and_setup": "...", "method": "...", "experiments": "...", "tags": ["tag1","tag2"], "topic": "领域/子领域", "methods": ["方法名1"]}

图片引用在段落中保持 `![](images/1.jpg)` 原样。公式用 `$...$` 或 `$$...$$`。只返回 JSON。"""


def paper_sections_prompt() -> str:
    return PAPER_SECTIONS_PROMPT


# ── Paper selection (used in paper.py crawler) ────────────────

PAPER_SELECTION_PROMPT = """你是一个论文筛选助手。根据用户的研究背景，从今日 arXiv 列表中选出 5 篇最值得阅读的论文。

## 用户背景
{user_md}

## 今日论文列表（🏆 = 已被顶会接收）
{papers_text}

## 筛选标准（按优先级排序）
1. 与用户研究方向（具身智能、机器人操作、强化学习）直接相关
2. 有 🏆 标记（已被顶会接收，质量有保证）
3. 有开源代码、仿真环境配置或真机实验结果
4. 具备实用价值，不偏向纯理论分析

## 任务
选出 5 篇论文：
- 3 篇最相关（与用户方向直接相关）
- 2 篇新颖（可能不直接相关但方法有趣或重要）

对每篇论文：
1. 用中文重写标题（避免生硬直译，突出核心创新）
2. 用中文写 80 字以内摘要（总结核心贡献，不是翻译原文摘要）
3. 给出选择理由（一句话，说明为什么值得阅读）

只返回 JSON 数组，不要任何其他文字：
[{{"arxiv_id": "2605.xxxxx", "title_cn": "中文标题", "abstract_cn": "中文摘要", "reason": "选择理由"}}]"""


def paper_selection_prompt(user_md: str, papers_text: str) -> str:
    return PAPER_SELECTION_PROMPT.format(user_md=user_md, papers_text=papers_text)


# ── Blog / News extraction prompts ────────────────────────────

BLOG_EXTRACTION = """你是一个AI技术资讯助手。阅读以下博客文章，输出结构化总结。只返回 JSON。

已知信息：标题"{title}"，来源 {source_name}，日期 {date}。

输出：
{{
  "summary": "2-3句话概括核心内容",
  "tags": ["小写英文标签"],
  "mentioned_projects": ["提到的开源项目名称"],
  "mentioned_models": ["提到的AI模型名称"],
  "mentioned_people": ["关键人物姓名"],
  "mentioned_orgs": ["公司/机构名称"]
}}

规则：mentioned_* 只提取有实际意义的名称，不包含来源自身。字段缺失用空数组。只返回 JSON。"""

NEWS_EXTRACTION = """你是一个AI新闻简报助手。阅读以下新闻文章，输出一句话总结和标签。只返回 JSON。

已知信息：标题"{title}"，来源 {source_name}，日期 {date}。

输出：
{{
  "summary": "一句话概括核心内容",
  "tags": ["小写英文标签"]
}}

规则：字段缺失用空数组。只返回 JSON。"""


def blog_prompt(title: str, source_name: str, date: str) -> str:
    return BLOG_EXTRACTION.format(title=title, source_name=source_name, date=date)


def news_prompt(title: str, source_name: str, date: str) -> str:
    return NEWS_EXTRACTION.format(title=title, source_name=source_name, date=date)


# ── Entity discovery prompts ──────────────────────────────────

MODEL_EXTRACTION = """从以下模型页面提取信息，只返回 JSON：
{{
  "name": "模型名",
  "provider": "开发方",
  "description": "2-3句说明核心能力",
  "parameters": "参数量（如 70B）",
  "architecture": "架构（如 MoE Transformer）",
  "modalities": ["text", "image"],
  "context_window": "上下文长度",
  "benchmarks": [{{"name": "MMLU", "score": "86.5"}}],
  "capabilities": ["推理", "代码生成"],
  "access": "open-source|open-weight|api-only|research-only",
  "paper_link": "技术报告链接",
  "license": "许可证"
}}
字段缺失用空数组或空字符串。只返回 JSON。"""

DATASET_EXTRACTION = """从以下数据集页面提取信息，只返回 JSON：
{{
  "name": "数据集名",
  "description": "2-3句说明内容和用途",
  "url": "HuggingFace/GitHub 链接",
  "size": "规模（如 1TB / 10M samples）",
  "format": "格式（如 JSONL/Parquet）",
  "modality": ["text", "image"],
  "tasks": ["问答", "摘要"],
  "languages": ["zh", "en"],
  "license": "许可证",
  "paper_link": "相关论文"
}}
字段缺失用空数组或空字符串。只返回 JSON。"""

PROJECT_EXTRACTION = """从以下项目页面提取信息，只返回 JSON：
{{
  "name": "项目名",
  "description": "2-3句说明项目功能",
  "repo_url": "GitHub 仓库链接",
  "tech_stack": ["Python", "PyTorch"],
  "features": ["主要特性1", "特性2"],
  "maturity": "活跃开发|生产可用|实验性|归档",
  "stars": "Star 数（如 12.5K）",
  "license": "许可证",
  "last_update": "最后更新日期"
}}
字段缺失用空数组或空字符串。只返回 JSON。"""
