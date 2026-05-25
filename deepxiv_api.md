 API 文档
欢迎使用代理数据接口API。该REST API为AI代理和开发者提供服务 并可高效访问各种格式的arXiv学术论文。

🎁 免费测试
试卷2409.05591和2504.21776在测试时无需认证即可使用。

⚡ 主要特征
🚀 快速 - Redis 缓存
🎯 按需装载
📦 多种格式
🔍 内置搜索
🌐 基础网址
https://data.rag.ac.cn/arxiv/
🔑 认证
大多数端点都需要有效的 API 令牌。你可以通过两种方式提供令牌：

方法1：授权头部
Authorization: Bearer YOUR_TOKEN_HERE
方法2：查询参数
?token=YOUR_TOKEN_HERE
🎁 免费论证（无需代币）
论文可以无需令牌访问。2409.055912504.21776

📝 获得代币
请访问 /注册注册创建账户并获得你的 API 令牌。每个代币包含每日10,000个免费请求。 还需要更多吗？请联系我们，分享您的使用场景。

🔌 API 端点
所有端点都使用相同的基础URL，但参数不同以指定数据格式。type

📋 获取纸质元数据
去 /arxiv/？type=head&arxiv_id={PAPER_ID}
返回结构化元数据，包括标题、摘要、作者、章节和统计数据。

参数
参数	类型	必修	描述
arxiv_id	弦	必修	arXiv论文编号（例如：2409.05591,2504.21776）
类型	弦	必修	一定是“头”
代币	弦	可选	API令牌（免费论文非必需）
响应场
标题：论文标题
摘要：纸质摘要
作者：作者列表
章节名称和元数据
token_count：论文中的代币总数
分类：arXiv 分类
publish_at：出版日期
📌 获取简要信息
去 /arxiv/？type=brief&arxiv_id={PAPER_ID}
返回简明的论文信息，包括标题、摘要、关键词、发表日期和引用次数。 非常适合快速总结和列表视图。

参数
参数	类型	必修	描述
arxiv_id	弦	必修	arXiv论文编号（例如：2409.05591,2504.21776）
类型	弦	必修	必须“简短”
代币	弦	可选	API令牌（免费论文非必需）
响应场
arxiv_id：arXiv 纸质ID
src_url：直接链接至PDF。
标题：论文标题
总结：AI生成的摘要（如有）
关键词：关键词列表（如有）
publish_at：出版日期
引用次数：引用次数
示例回应
{
“arxiv_id”：“2409.05591”，
“src_url”：“https://arxiv.org/pdf/2409.05591”，
“标题”：“论文标题”，
“总结”：“简要总结......”，
“关键词”：“人工智能，”机器学习“，
”publish_at“：”2024-09-05“，
”引用数“：42
}
👀 预览论文内容
去 /arxiv/？type=preview&arxiv_id={PAPER_ID}
返回可配置的论文字符数，方便快速预览。 默认是10,000字符，但你可以从100到100,000字元之间调整。 适合移动设备或快速浏览介绍时使用。

参数
参数	类型	必修	描述
arxiv_id	弦	必修	arXiv 纸质ID
类型	弦	必修	一定是“预览”
人物	整数	可选	返回字符数（默认：10000，范围：100-100000）
响应场
预览：前 N 字符（可配置）
is_truncated：内容是否被截断
total_characters：完整文档中的总字符数
preview_characters：真实角色预览
📄 获取完整内容
去 /arxiv/？type=raw&arxiv_id={PAPER_ID}
以Markdown格式返回完整的论文内容。

参数
参数	类型	必修	描述
arxiv_id	弦	必修	arXiv 纸质ID
类型	弦	必修	一定是“生的”
📑 获取具体部分
去 /arxiv/？type=section&arxiv_id={PAPER_ID}§ion={SECTION_NAME}
返回论文特定部分的内容（例如，“引言”、“结论”）。

参数
参数	类型	必修	描述
arxiv_id	弦	必修	arXiv 纸质ID
类型	弦	必修	一定是“分区”
部分	弦	必修	章节名称（例如，“引言”、“方法”）
📊 获取完整的JSON
去 /arxiv/？type=json&arxiv_id={PAPER_ID}
返回包含所有部分和元数据的完整结构化JSON文件。

🌐 获取HTML视图
去 /arxiv/？type=markdown&arxiv_id={PAPER_ID}
返回一个精美渲染的HTML页面，供浏览器查看。

快速访问
🌐 HTML 视图（2409.05591）
👀 预览内容
📋 格式化元数据（2504.21776）
🔍 搜索与回收
去 /arxiv/？type=retrieve&query={QUERY}
对arXiv、bioRxiv和medRxiv进行统一语义检索。 由上游服务驱动（语义+节+RoC索引，并可选进行细分重新排序）， 再加上代币认证、每日配额和Redis缓存。jianlv retrieval

资料来源
📚 arxiv（默认）
🧬 BiorXIV
🏥 medrxiv
参数
参数	类型	必修	描述
类型	弦	必修	一定是retrieve
查询	弦	必修	搜索查询（最多500个字符）
资料来源	弦	可选	arxiv（默认） /biorxiv / medrxiv
top_k	整数	可选	结果数，1–100（默认：10）
偏移	整数	可选	分页偏移，0–10000（默认：0）
作者	array[字符串]	可选	作者列表（筛选和影响排名）。对每个值重复参数。
组织	array[字符串]	可选	组织列表（筛选并影响排名）。对每个值重复参数。
date_search_type	弦	可选	between / exact / after / before.必须与 配对。date_str
date_str	字符串 |array[字符串]	可选	格式 / / 。对于 ，重复该参数两遍（开始，结束）。YYYYYYYY-MMYYYY-MM-DDbetween
min_citation	整数	可选	最低引用次数（筛选，无排名影响）
类别	array[字符串]	可选	类别过滤器，例如，（无重秩影响）cs.AIcs.CL
search_funcs	array[字符串]	可选	可用的索引类型。默认["metadata","section","roc"]
use_fine_rerank	布尔	可选	召回后施加罚级重置（默认：true)
return_contents	布尔	可选	返回检索的部分内容（默认：false)
return_roc	布尔	可选	返回检索的RoC列表（默认：false)
响应格式
ID 字段名称紧跟请求的 ： / / 。sourcearxiv_idbiorxiv_idmedrxiv_id

{
“status”： “success”，
“total_count”： 3，
“result”： [
{
“arxiv_id”： “2506.18871”，
“score”： 0.9475，
“title”： “论文标题”，
“tldr”： “...”，
“abstract”： “...”，
“authors”： [{ “name”： “...”， “orgs”： [“...”] }]，
“url”： “https://arxiv.org/abs/2506.18871”，
“date”： “2025-06-23T17：38：54Z”，
“citation_count”： 217，
“categories”： [“cs.CV“]，
”contents“： [{ ”section_name“： ”...“， ”section_contents“： [”...“] }]， // 当 return_contents=true
”roc“： [”...“] // 当 return_roc=true
    }
  ]
}
🎁 免费查询
这些查询不需要令牌（大小写无分，完全匹配）：

变压器
注意力机制
大型语言模型
⚠️ 迁移说明：遗留参数 ， ， ， ， 不再支持。改用 ，，代替。sizesearch_modebm25_weightvector_weightdate_fromdate_totop_kdate_search_typedate_str

📈 获取热门信号
去 /arxiv/trending_signal？arxiv_id={PAPER_ID}
获取论文的社交媒体互动指标，包括推文、点赞、观看和回复。 跟踪论文在研究界的趋势。

参数
参数	类型	必修	描述
arxiv_id	弦	必修	arXiv 论文编号（例如 2409.05591）
代币	弦	必修	API 令牌（所有请求必用）
响应场
arxiv_id：arXiv 纸质ID
total_tweets：提及该论文的推文总数
total_likes：所有推文的点赞总数
total_views：所有推文的总浏览量
total_replies：关于该论文的推文总回复数
first_seen_date：当这篇论文首次被提及时
last_seen_date：最近一次提及
示例回应
{
“arxiv_id”：“2409.05591”，
“total_tweets”：150，
“total_likes”：3200，
“total_views”：25000，
“total_replies”：45，
“first_seen_date”：“2024-09-05T10：30：00”，
“last_seen_date”：“2024-09-10T14：20：00”
}
使用场景
📊 论文传播与影响
🔥 识别您所在领域的热门论文
📅 监控交战时间线
🎯 发现有影响力的研究
💡 注：如果论文没有社交媒体互动，你会收到404错误。 对于尚未在推特上被讨论的论文来说，这种情况很常见。

🏥 PMC端点
访问PubMed Central（PMC）研究文章。PMC是一个免费的生物医学和生命科学期刊文献全文档案。

🎁 免费测试
论文PMC544940和PMC514704无需身份验证即可进行测试。

🌐 基础网址
https://data.rag.ac.cn/pmc/
📋 获取PMC纸质元数据
去 /pmc/？type=head&pmc_id={PMC_ID}
返回结构化元数据，包括标题、DOI、摘要、作者、类别和出版日期。

参数
参数	类型	必修	描述
pmc_id	弦	必修	PMC纸质身份证（例如，PMC544940，PMC514704）
类型	弦	可选	必须是“头”（默认）
代币	弦	可选	API令牌（免费论文非必需）
响应场
pmc_id：PMC纸质身份证
标题：论文标题
doi：数字对象标识符
摘要：纸质摘要
作者：作者列表
分类：医学学科类别
publish_at：出版日期
📊 获取PMC完整JSON
去 /pmc/？type=json&pmc_id={PMC_ID}
返回完整的结构化JSON文件，包含完整的纸质内容和元数据。

参数
参数	类型	必修	描述
pmc_id	弦	必修	PMC纸质身份证（例如，PMC544940，PMC514704）
类型	弦	必修	必须是“json”
代币	弦	可选	API令牌（免费论文非必需）
快速访问
📋 PMC元数据（PMC544940）
📊 完整JSON（PMC514704）
⚠️ 错误处理
HTTP 状态码
代码	含义	描述
200	成功	请求成功
400	糟糕的请求	无效参数
401	未经授权	无效或缺少令牌
404	未找到	未找到纸张
429	请求太多	超过费率限制
503	服务不可用	检索服务错误
📊 速率限制
每个API代币每日限制为1万个免费请求。 超过这个限制时，你会收到错误。 需要更高的限制吗？请联系tommy[at]chien.io 了解你的使用场景。429 Too Many Requests

检查使用情况
去 /stats/usage？days=7
查看您过去N天（1-30天）的使用统计数据。