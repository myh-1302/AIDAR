
持续扫描 AI 社区动态,新模型、论⽂、开源⼯具、技术路线
## 目标
得到信息，LLM自动分析信息，总结信息，并展示，由我们来决定要不要关注，怎么关注，怎么利用这些信息，内部决策者每周要回答"这个新模型 / 框架 / 路线，值不值得我们投⼊资源跟进"这
类问题，所以需要⼀个智能化系统帮助跟踪和评测，输出经验证的辅助决策报告。
## 来源的平台
github-代码托管平台，开源项目和工具的主要发布地
huggingface，魔塔-数据集和模型
arxiv-查找论文
大厂的技术博客：
国外：亚马逊、微软、谷歌、Meta、OpenAI，Anthropic、DeepMind、Netflix等
国内：阿里巴巴、百度、字节跳动、华为、腾讯等
科技媒体：TechCrunch、The Verge、Wired、VentureBeat等-报道最新的AI技术和趋势
视频平台：YouTube、B站等-关注AI领域的频道和博主，获取最新动态和技术解读
社交媒体：Twitter、小红书、微信公众号、知乎等-关注AI领域的专家、研究人员和从业者，获取最新动态和观点
论坛社区：Reddit、Stack Overflow、Hacker News,csdn，掘金，博客园等-讨论和分享技术经验
技术会议：NeurIPS、ICML、CVPR、ACL，ICLR，AAAI，ICRA，ICCV，IROS，ECCV等-了解最新研究成果和技术趋势
技术文档网站-学习怎么使用
总结：追踪人物，追踪公司，追踪技术，追踪论文，追踪工具
## 如何得到这些信息
1. Rss订阅：获取信息
https://github.com/JackyST0/awesome-rsshub-routes
https://github.com/DIYgod/RSSHub
2. 开源的工具
https://github.com/sansan0/TrendRadar
https://github.com/gsscsd/big_model_radar
https://github.com/DeepXiv/deepxiv_sdk
3. 写的还不错的，可以借鉴的
https://xiaoxiong20260206.github.io/ai-insight-public/
https://radarai.top/trends
4. skill
https://github.com/mvanhorn/last30days-skill
https://github.com/zarazhangrui/follow-builders
5. agent
https://github.com/HKUDS/nanobot
6. rag
https://github.com/HKUDS/LightRAG
7. 官方api
https://modelscope.cn/openapi/v1


## 初步思路
在nanobot的基础上，增加订阅这些信息的能力，还要增加展示的能力，前端风格得重新设计
如何存储这些信息？建立知识库
如何分析这些信息？
如何选出有价值的信息？
如何管理好这些信息？
能够快速迭代，复现，验证，学习，总结，输出报告，agent帮助完成
根据rss订阅，利用scrapy爬取信息
首先需要将想要爬取的信息源的rss链接收集起来，放在一个文件里，爬虫从这个文件里读取链接，进行爬取，爬取工具选择：scrapy，或者付费的api
维护：每天定时爬取，更新数据库，删除过期信息，保持数据的准确性和时效性

探究modelscople的api，利用官方api获取数据集和模型的信息
模型：获取任务列表 from modelscope.utils.constant import Tasks，根据任务列表指定每个任务最多爬取50(page_size)*60，获取每个模型的元数据，共获得23253个模型
## 思考
需求：是注重技术的先进性，还是落地速度与可实际运作
决策与价值维度，能力边界：对于一个技术而言是侧重其推理速度与性能，还是部署成本，生态成熟度，社区活跃度，与业务的匹配度
时效性：不同信息源的更新频率不同，如何保证信息的时效性(按时还是按日或者按周)，如何有效处理过期信息(归档总结很重要，不仅要关心最新趋势，还要关注历史给我们的启示)，如何处理信息过载(过滤和优先级排序很重要，关注对我们最有价值的信息，避免被大量无关信息淹没)
后续如何跟进：持续关注，真实跑实验，深入分析，扩展关联信息，是要作出一个产品，还是输出一份决策报告
