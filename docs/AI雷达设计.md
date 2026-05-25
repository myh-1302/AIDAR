# 我的方案
该系统应该使用像[Nanobot](https://github.com/HKUDS/nanobot)这样轻量级的Agent架构，结合[Crawl4AI](https://github.com/unclecode/crawl4ai)和[MinerU](https://github.com/opendatalab/MinerU)工具能够从多种信息源（如论文、博客、社交媒体等）自动爬取和解析内容，并通过分层过滤机制确保输出的质量和相关性，最后使用[lightrag](https://github.com/HKUDS/LightRAG)存入知识库中。该系统应该具备对于爬取内容的状态管理能力，能够跟踪每条信息的来源、处理状态等元信息，以便后续分析和优化。能够定时执行爬取任务，并根据用户画像动态调整搜索策略，确保持续获取与内部业务相关的最新技术动态和趋势。


# 对题目本身的质疑与假设


1. **“工程价值能力边界”的定义模糊**  
   题目要求评测“工程价值能力边界”，但没有给出具体评估维度。  
   **我的假设**：对于MVP阶段，暂以“是否能在内部业务场景中快速验证”为核心价值指标，后续可加入指标（如推理速度等）。

2. **“内部决策者”的具体身份和决策粒度不明确**  
   决策者是技术负责人还是产品经理？他们关注的是战略方向还是具体技术选型？  
   **我的假设**：决策者是技术负责人，每周需要判断“是否投入1~2人进行POC”。因此输出应聚焦于：① 技术亮点与风险；② 与内部业务的相关性；③ 预计投入产出比。

3. **“智能化系统”应自动化的程度**  
   题目没有明确哪些环节必须全自动、哪些可以人机协同。  
   **我的假设**：MVP阶段采用**人工校验+自动采集**的半自动化模式，降低初期幻觉和信息噪声风险。



## 二、方案设计

### 整体架构图
![alt text](<ChatGPT Image 2026年5月25日 17_02_58.png>)

### 关键模块说明

#### 1. 信息源层
工具项目：github
数据集和模型：huggingface，modelscope
论文：arxiv：cs.AI，cs.CL，cs.CV，cs.LG，stat.M
大厂的技术博客：亚马逊、微软、谷歌、Meta、OpenAI，Anthropic、DeepMind、Netflix等
国内：阿里巴巴、百度、字节跳动、华为、腾讯等
科技媒体：TechCrunch、The Verge、Wired、VentureBeat等-报道最新的AI技术和趋势
视频平台：YouTube、B站等-关注AI领域的频道和博主，获取最新动态和技术解读
社交媒体：Twitter、小红书、微信公众号、知乎等-关注AI领域的专家、研究人员和从业者，获取最新动态和观点
论坛社区：Reddit、Stack Overflow、Hacker News,csdn，掘金，博客园等-讨论和分享技术经验
技术会议：NeurIPS、ICML、CVPR、ACL，ICLR，AAAI，ICRA，ICCV，IROS，ECCV等-了解最新研究成果和技术趋势
技术文档网站-学习怎么使用
**总结：追踪人物，追踪公司，追踪技术，追踪论文，追踪工具**

信息源通过 `sources.json` 配置，支持以下类型：

```json
[
  {
    "name": "Mark Chen",
    "channels": [
      {"platform": "x", "url": "https://x.com/markchen90"}
    ],
    "category": "person",
    "priority": 3
  },
  {
    "name": "OpenAI",
    "channels": [
      {"platform": "rss", "url": "https://openai.com/news/rss.xml"},
      {"platform": "x", "url": "https://x.com/OpenAI"},
      {"platform": "github", "url": "https://github.com/openai"}
    ],
    "category": "company",
    "priority": 3
  },
  {
    "name": "arXiv CS.AI",
    "channel": {"platform": "rss", "url": "https://rss.arxiv.org/rss/cs.AI"},
    "category": "paper",
    "priority": 1
  },
  {
    "name": "Hugging Face Blog",
    "channel": {"platform": "rss", "url": "https://huggingface.co/blog/feed.xml"},
    "category": "blog",
    "priority": 3
  },
  {
    "name": "modelscope models",
    "channels": [
      {"platform": "modelscope", "url": "https://modelscope.cn/openapi/v1/models"}
    ],
    "category": "model",
    "priority": 3
  },
  {
    "name": "modelscope datasets",
    "channels": [
      {"platform": "modelscope", "url": "https://modelscope.cn/openapi/v1/datasets"}
    ],
    "category": "dataset",
    "priority": 3
  }
]
```

**优先级分级**：`priority=1-5`，数字越小优先级越高。

#### 2. 采集与解析模块

- **[Crawl4AI](https://github.com/unclecode/crawl4ai)**：处理普通网页 → 输出干净Markdown，内置LLM提取摘要和标签。
  **1. 生成干净的Markdown：非常适合RAG流水线或直接导入LLMs。
  2. 结构化提取：使用CSS、XPath或基于LLM的提取方法解析重复模式。
  3. 高级浏览器控制：钩子、代理、隐匿模式、会话重用——细粒度控制。
  4. 高性能：并行爬行、基于区块的提取、实时应用场景。
  5. 开源：无强制API密钥，无付费墙——人人都能访问自己的数据**

- **[MinerU](https://github.com/opendatalab/MinerU)**：处理PDF论文 → 转为结构化Markdown，保留图表位置。
![alt text](image-2.png)

**将pdf经过VLM识别转化为标准的.md和.json格式，方便后续的LLM进行处理和总结。**
- **[GitHub Daily Rank](https://github.com/OpenGithubs/github-daily-rank)**：Github开源项目：每天📈飙升榜 top10，每天早上8：30更新


不同平台采用不同的爬取策略：

| 平台 | 策略 |
|------|------|
| RSS | 直接爬取 feed，获取链接和摘要，再判断是否深入抓取 |
| X  | 爬取用户主页，内容短小，信息量有限 |
| ModelScope | 调用 OpenAPI 获取模型/数据集元数据，适合结构化提取 |
| GitHub | 官方 API 获取仓库信息，配合 daily-rank 榜单 |

#### 3. 存储结构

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

#### 4. 内容分级过滤策略

所有新 item 经过四层过滤：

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
  计算 score = priority_factor × recency_score × (0.6×source_weight + 0.4×llm_relevance)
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

**评分因子说明**：
- `recency_score`：24小时内=1，7天内=0.5，更早=0.2
- `priority_factor`：来自 `sources.json`（1~3）
- `source_weight`：RSS/官方博客=1.0，社交媒体=0.6，论坛=0.4
- `llm_relevance`：由LLM判断与“内部业务标签库”的匹配程度

#### 5. 搜索策略

- **定时搜索**：每天/每周定时执行，获取最新内容。每天总结当前热点话题、技术趋势、值得关注的论文和项目。
- **用户需求驱动搜索**：根据用户画像 `USER.md`（包含兴趣、需求、关注领域）进行定向深入搜索，与智能体对话后定期更新画像。

### 输出示例：Daily Digest

每日生成的摘要文件格式如下：

```markdown
# AI技术雷达日报 - 2026-05-25

## 🔥 Tier 1 - 头条
### 1. [OpenAI] GPT-5 技术报告发布
- 摘要：...（200字）
- 工程价值：推理速度提升40%，支持100万token上下文
- 跟进建议：建议下周安排POC
- 链接：https://...

## 📄 Tier 2 - 摘要
### 2. [arXiv] 一种新的MoE训练方法
- 摘要：...
- 相关度：80%
...
```
### 6.一些能用上的工具
## 1. [DeepXiv](https://github.com/DeepXiv/deepxiv_sdk)
![alt text](image.png)
DeepXiv 围绕 agent 最关键的两类论文工作流构建：

**搜索 + 渐进式内容访问 —— 按层读取论文，而不是一上来就读全文。
热点发现 + 热度信号 —— 知道现在什么最值得看。**

它的核心思想：agent 应该先搜、再快速判断、再只精读最值钱的部分，而不是无脑加载搜索到的全部的论文。
## 2. [Nanobot](https://github.com/HKUDS/nanobot)
![alt text](image-1.png)

**超轻量级：稳定且长时间运行的代理行为，核心小巧且易读。
研究准备：代码库有意设计得足够简单，便于研究、修改和扩展。
实际操作：聊天频道、API、内存、MCP和部署路径都已经内置了。
可破解：你可以快速开始，然后深入仓库文档，而不是庞大的落地页。**

## 3.[LightRAG](https://github.com/HKUDS/LightRAG)
![alt text](image-3.png)
**LightRAG采用创新的双层级检索架构，结合向量搜索和知识图谱技术，提供更精准的信息检索能力。**
扩展：**[raganything](https://github.com/HKUDS/raganything)**，将RAG能力扩展到任何数据源和格式，支持文本、图像、表格等多模态数据的检索和生成。
![alt text](image-5.png)

## 三、关键设计决策

### 1. 为什么采用轻量级Agent架构而不是固定流程？

**理由**：固定流程过于死板，无法得到用户画像和动态调整搜索策略。轻量级Agent架构允许根据用户反馈和内容变化灵活调整爬取频率、内容优先级等。
**取舍**：大模型可能会出现幻觉，但通过人工校验和分层过滤可以有效控制质量，同时保持系统的适应性和可扩展性。

### 2. 为什么借鉴 DeepXiv、LightRAG 等工具？

- **DeepXiv** 的分层阅读思想：先搜索、再快速判断、再精读最有价值的部分，避免无脑加载全部论文。  
- **LightRAG** 的双层检索架构（向量+知识图谱）用于后续用户查询增强。  
- **Crawl4AI** 的干净Markdown输出直接适合LLM处理。  
- **MinerU** 解决PDF解析这一实际痛点。

### 3. 为什么要有过滤机制和状态管理？
**理由**：爬取的内容质量参差不齐，直接全部给大模型，让大模型自行总结可能产生偏差。通过分层过滤和人工校验，可以保证进入摘要阶段的内容质量较高，提升最终输出的可靠性和价值。同时状态管理可以帮助我们跟踪和管理爬取过程中的各种状态信息。
**取舍**：增加了系统复杂度和人工成本，但对于后续维护和优化是有必要的，可以有效控制信息质量，降低幻觉风险，提高信息管理能力。
### 4.为什么要保存原始数据和处理后的数据？
**理由**：原始数据（如PDF、网页Markdown）保留了完整信息，便于后续深入分析和复盘。处理后的数据（如摘要、标签）则直接服务于决策者，满足快速获取关键信息的需求。两者结合可以兼顾信息的完整性和可用性。


## 四、LLM使用说明

### 由LLM生成的内容
架构图：我自己在纸上撰写的流程图，然后由chatgpt生成。
内容过滤策略：我提出了过滤的想法，然后由deepseek帮我生成



---
