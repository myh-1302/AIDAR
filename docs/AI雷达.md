# 信息源
工具：github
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
# 一些可以借鉴的工具
## 1. DeepXiv
https://github.com/DeepXiv/deepxiv_sdk
![alt text](image.png)
DeepXiv 围绕 agent 最关键的两类论文工作流构建：

**搜索 + 渐进式内容访问 —— 按层读取论文，而不是一上来就读全文。
热点发现 + 热度信号 —— 知道现在什么最值得看。**

它的核心思想：agent 应该先搜、再快速判断、再只精读最值钱的部分，而不是无脑加载搜索到的全部的论文。
## 2. Nanobot
https://github.com/HKUDS/nanobot
![alt text](image-1.png)

**超轻量级：稳定且长时间运行的代理行为，核心小巧且易读。
研究准备：代码库有意设计得足够简单，便于研究、修改和扩展。
实际操作：聊天频道、API、内存、MCP和部署路径都已经内置了。
可破解：你可以快速开始，然后深入仓库文档，而不是庞大的落地页。**
## 3. MinerU
https://github.com/opendatalab/MinerU
![alt text](image-2.png)

**将pdf经过VLM识别转化为标准的.md和.json格式，方便后续的LLM进行处理和总结。**
## 4.LightRAG
https://github.com/HKUDS/LightRAG
![alt text](image-3.png)
**LightRAG采用创新的双层级检索架构，结合向量搜索和知识图谱技术，提供更精准的信息检索能力。**
扩展：**raganything**，将RAG能力扩展到任何数据源和格式，支持文本、图像、表格等多模态数据的检索和生成。
![alt text](image-5.png)
## 5.Crawl4ai
https://github.com/unclecode/crawl4ai
**1. 生成干净的Markdown：非常适合RAG流水线或直接导入LLMs。
2. 结构化提取：使用CSS、XPath或基于LLM的提取方法解析重复模式。
3. 高级浏览器控制：钩子、代理、隐匿模式、会话重用——细粒度控制。
4. 高性能：并行爬行、基于区块的提取、实时应用场景。
5. 开源：无强制API密钥，无付费墙——人人都能访问自己的数据。**
## 6.Github-daily-rank
https://github.com/OpenGithubs/github-daily-rank

Github开源项目：每天📈飙升榜 top10，每天早上8：30更新
# 计划
## 搜索策略
### 1.定时搜索：每天/每周定时搜索，获取最新内容。
每天总结当前热点话题和技术趋势与值得关注的论文和项目。
### 2.用户需求驱动搜索：根据用户的兴趣和需求，进行定向深入搜索。
事先准备用户画像‘USER.md’，包含用户的兴趣、需求、关注的领域等信息，与智能体对话后进行定期更新。


## 内容获取模式
**核心原则：能用官方 API 的，绝不爬页面**
### 模式 A：直接从网页获取内容（Web-based）
博客、新闻、帖子、模型、数据集——内容直接通过 URL 获取。**Crawl4AI 内置 LLM 策略完成爬取+结构化提取**。
## 模式 B：下载型内容（File-based）
论文、项目源码——内容无法直接从网页获取完整信息。必须**先解析→再 LLM分析总结**。
## 输入：`sources.json`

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
## 各类型爬取流程
由不同的**platform**来制定不同的爬取策略
- **rss**：直接爬取 RSS feed，获取最新内容链接和摘要，再判断要爬取的链接。
- **x**：爬取用户主页，对于推特等社交媒体，需要制定特定的爬取策略，但是爬取的内容一般比较短，信息量有限。
- **modelscope**：爬取模型和数据集信息，适合直接爬取后进行结构化提取。
- **github**：官方API可以直接获取作者的仓库信息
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
## 内容分级过滤策略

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