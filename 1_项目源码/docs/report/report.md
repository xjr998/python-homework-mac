《Python程序设计实验》期末设计报告

课程：Python程序设计实验　　学年学期：2026 学年 第 1 学期


设计题目

基于本地多智能体编排的简历优化与求职信生成器设计与实现

题号Q17。填写依据为已保存源码、SQLite记录、模拟产物与开发环境测试；本稿为AI辅助完成的Mac待本人核实稿。学院、指导教师与正式提交日期尚未提供。


学生信息

| 项目 | 内容 | 项目 | 内容 |
| --- | --- | --- | --- |
| 学院 | 待本人填写 | 专业 | 人工智能 |
| 年级 | 2026级 | 班级 | 人工智能1班 |
| 学号 | 202623101277 | 姓名 | 李舒 |
| 指导教师 | 待本人填写 | 提交日期 | 待本人填写 |


撰写与提交规范（动笔前必读）

本报告必须使用《Python程序设计实验》期末设计报告标准模板（即本文件）撰写，提交为 .doc 格式。

正文小四号字、1.5 倍行距；一级标题四号加粗，二级标题小四号加粗。

源码不粘贴全文：仅摘录关键片段，并标注文件路径（见 1_项目源码/）。

所有截图、数据、测试结果均须来自本人运行，严禁伪造。

与 AI 工具（网页大模型 / 智能体 IDE）的全部交互记录另见 10_网页大模型对话记录.md、11_智能体IDE对话记录.md，本报告第 5 章须与之对应。


1 需求分析与目标

1.1 项目背景与需求分析

求职者需要根据目标岗位说明（JD）整理自己的简历，但直接要求大模型“润色”容易产生两个问题：匹配程度无法复算，改写可能夸大角色或补造数字。本项目面向有真实简历材料的学生，将文档解析、经历匹配、表达整理与质量检查组合成可在本机运行的工具。

输入是一份含文字层的PDF或DOCX，以及用户粘贴的JD。输出包括优化简历Markdown/DOCX、Before/After对照、求职信TXT、ATS关键词报告JSON和按run_id组织的真实磁盘产物。用户可以沿着关键词、原文Bullet编号与数字出处逐项核实结果。

边界是只使用上传、粘贴与明确标注的自建模拟数据；不抓取招聘网站，不自动投递，不推断不存在的学历、技能或成果，不处理人脸、证件或扫描件OCR。系统不承诺录用，所有“建议补充”都需要本人提供证据后才能用于投递。

1.2 设计目标与验收指标

设计目标同时覆盖功能、可复算指标和事实约束。下表目标用于开发验收；是否达标须结合第4章的具体样例与执行环境判断，不能把模拟样例的高分当作真实用户效果。

| 编号 | 设计目标 | 验收指标（可量化） | 验证方式 |
| --- | --- | --- | --- |
| G1 | 可复算的岗位匹配 | ATS≥70%；公开分子、分母与同义词 | JSON逐词核对、独立复算脚本 |
| G2 | 事实与数字可溯源 | 量化Bullet≥60%；新增无出处数字=0 | 同一Bullet前后对照、reviewer证据 |
| G3 | 完整STAR与求职信 | 完备样例STAR=100%；信件300—400字符 | 原文四类证据、非空白字符计数 |
| G4 | 可观测且隔离的流水线 | Agent≥3；并发错归属事件=0 | 七Agent注册、并发及真实SSE测试 |
| G5 | 有边界的质检回灌 | 负例有回灌；重写≤2；极限词=0 | feedback_history、事件与硬拦截测试 |


2 技术方案与环境

2.1 总体架构设计

系统由FastAPI、EventBus、Orchestrator、BaseAgent和七个业务Agent组成。FastAPI接受本地上传、发布SSE进度并提供下载；Orchestrator登记DAG节点和依赖边，按顺序分发payload；各Agent不互相import，通过编排器交换payload并向EventBus发布阶段事件。

主数据流为resume_parser→jd→highlight→optimizer→coverletter→ats→reviewer。reviewer发现ATS、量化或用语问题后，将反馈交回optimizer。最多重写两次；若改写结果不再变化，则停止循环并标为needs_input，要求补充真实材料。

一次任务使用独立UUID作为run_id。前端先POST /api/runs创建任务，再用EventSource连接/api/events；收到connected事件后才POST /api/generate。事件先写SQLite，SSE按run_id和seq读取；Last-Event-ID用于断线回放。最终文件写到outputs/<run_id>/，结构化结果同时写入数据库。

2.2 技术选型与依据

本题不引入向量数据库：每次只有一份简历与一份JD，语料规模小，且验收指标要求关键词真实出现。当前实现采用jieba分词、英文技术词提取、固定同义词表和真实子串匹配；没有实现BM25。模板中的“jieba+BM25”适用于检索型项目，本题不为凑技术栈加入不需要的排序器。

PDF和DOCX文字提取分别交给pypdf与python-docx，分段、数字扫描、匹配与导出都在本机完成。SQLite只需一个本地数据库文件，无需额外服务。项目不引入生图、生视频、数字人、换脸、声音复刻或需要授权Key的其他商业API。

DeepSeek是可选的文本辅助入口，统一封装在backend/llm.py。模型可以建议经历顺序与STAR原文片段；只有逐字存在于对应Bullet中的片段才会采纳。求职信请求使用自由文本response_format=text；在线参考稿不自动视为事实已核实，最终可核实信件使用本地证据模板。

默认不开启在线模式。只有用户勾选同意并在backend/.env配置Key时，经过常见电话、邮箱、身份证号等脱敏的文本才会发送至DeepSeek。自动脱敏不能保证识别全部身份线索，应先手工匿名化。超时范围60—120秒，默认90秒，网络或响应异常使本次任务降级到本地流程。

2.3 运行环境与依赖

本版交付目标为macOS Apple Silicon，用户指定M1。随包CPython3.12.16原生ARM64，源于Astral python-build-standalone 20261215；所有第三方库放在runtime/python/lib/python3.12/site-packages，不建venv，不使用系统Python、Homebrew或Rosetta。

本机macOS26.7.3 arm64上实际执行随包解释器、lxml/pydantic_core原生扩展与FFmpeg。start.command使用LF、执行位和相对路径，脚本通过bash真实运行；服务默认127.0.0.1:8766。新应用标识与目录指纹区分其他副本，停止口令0600，只停止本实例。

FFmpeg/FFprobe实际版本6.0，来自eugeneware/ffmpeg-static b6.1.1发布资产，标签与二进制版本应区分。8个本地小块逐块/整体校验后恢复原生工具，空目录恢复与H264测试通过。Python完整复制到含中文/空格的新目录后依赖可正常导入。测试色块仅用于编码验证，不是学生演示视频。

用户本人M1的Finder双击、第二台Mac、真实截图和录屏尚待本人操作。原课程指定Windows启动与录屏；本版是用户另行要求的Mac适配，不能自动当作Windows验收完成。未关闭Gatekeeper或移除系统安全机制，项目未做Apple公证。

| 类别 | 名称 / 版本 | 用途 |
| --- | --- | --- |
| 交付解释器 | Python3.12.16 ARM64便携版 | macOS Apple Silicon解释器 |
| 开发验证 | macOS26.7.3 / 本包Python3.12.16 | 实际自动与HTTP测试环境 |
| Web核心 | FastAPI0.115.12 / uvicorn0.34.2 | 本地API、SSE与静态页面 |
| 文档解析 | pypdf5.9.0 / python-docx1.1.2 | PDF/DOCX读取与DOCX导出 |
| 分词与HTTP | jieba0.42.1 / httpx0.28.1 | 本地词表提取、可选文本请求 |
| 存储 | SQLite（Python标准库） | 任务、事件与每轮结果 |
| 开源工具 | FFmpeg/FFprobe6.0 | 本人录屏后的转码与检查 |
| 依赖锁定 | requirements-lock.txt（22项目） | 精确版本与Mac原生目标依赖 |

2.4 数据库设计（SQLite）

数据库文件为data/app.sqlite3。建表SQL位于backend/store.py的Store.__init__，使用SQLite与WAL模式，每次操作独立连接、事务提交后显式close。下表列出全部字段，三个主键分别自动建立唯一索引。

runs以run_id为主键；events以(run_id,seq)为复合主键；agent_records以(run_id,agent,iteration)为复合主键。事件查询按run_id与seq排序，Agent记录保留各轮结果。系统未保存Key，也不持久化原始HTTP异常正文；简历文本与结果会保存在本机，应注意电脑访问权限。

| 表名 | 字段 | 类型 | 说明 |
| --- | --- | --- | --- |
| runs | run_id | TEXT PK | 任务UUID；自动唯一索引 |
| runs | status | TEXT | waiting/running/completed等终态 |
| runs | created_at / updated_at | TEXT | 创建、更新时间，NOT NULL |
| runs | result_json | TEXT | 最终结构化结果JSON |
| runs | error | TEXT | 可操作错误，不存原始HTTP正文 |
| events | run_id | TEXT | 复合主键第1项 |
| events | seq | INTEGER | 复合主键第2项；同任务递增 |
| events | event_json | TEXT | 持久事件；(run_id,seq)唯一 |
| agent_records | run_id | TEXT | 复合主键第1项 |
| agent_records | agent | TEXT | 复合主键第2项，Agent名 |
| agent_records | iteration | INTEGER | 复合主键第3项，轮次 |
| agent_records | payload_json | TEXT | 本轮输出JSON，不存Key |
| agent_records | created_at | TEXT | 记录创建时间，NOT NULL |


3 核心功能与编码实现

3.1 模块设计与职责

七个Agent均继承backend/agents/base.py中的BaseAgent，并实现run(payload)。基类统一发布started/completed事件并记录每轮结果，编排器负责顺序、反馈、导出和终态。下表列出输入、处理及输出，业务Agent之间不存在相互import。

| Agent | 输入、处理与输出 | 边界 / 质量控制 |
| --- | --- | --- |
| resume_parser_agent | 文件→文字与分段→Bullet编号 | 坏文件/扫描件等明确拒绝 |
| jd_agent | JD→要求/职责→冻结关键词 | 无有效词则终止 |
| highlight_agent | 原文+词表→亮点、差距与迁移证据 | 缺词只作建议，不写成已掌握 |
| optimizer_agent | 证据+反馈→STAR与前后对照 | 无原文片段拒绝，缺项标建议 |
| coverletter_agent | 匹配证据→最终信件/在线参考 | 在线稿初检后仍标未核实 |
| ats_agent | 关键词+事实→命中、位置与比例 | 不计建议/JD/免责声明 |
| reviewer_agent | 全部结果→质量检查与回灌反馈 | 不足回灌；硬失败阻止导出 |

3.2 关键代码解读

以下片段来自当前源码，路径均相对于1_项目源码。行号对应生成本稿时的实际文件；只摘录与设计决策相关的短片段，没有粘贴整个项目。

文件：backend/main.py，第88—91行。设计意图：SSE使用同步subscribe；connected事件用于确认订阅已建立。

 88  async def gen():

 89      nonlocal cursor

 90      with bus.subscribe(run_id) as queue:  # 同步方法，不加await。

 91          yield "event: connected\ndata: " + json.dumps({"run_id": run_id}) + "\n\n"

文件：backend/main.py，第105—105行。设计意图：StreamingResponse接收gen()返回的生成器，而不是函数对象。

105  return StreamingResponse(gen(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

文件：backend/agents/ats_agent.py，第11—16行。设计意图：逐个关键词检查同义词真实子串，保留规范化位置。

 11  for keyword in payload["jd_info"]["keywords"]:

 12      evidence = []

 13      for alias in aliases(keyword):

 14          start = normalize(text).find(normalize(alias))

 15          if start >= 0:

 16              evidence.append({"alias": alias, "normalized_start": start})

文件：backend/agents/reviewer_agent.py，第13—20行。设计意图：量化比例按原文事实统计，数字只能来自同一条before。

 13  for bullet in bullets:

 14      quantified += is_quantified(bullet["evidence_text"])

 15      star_count += not bullet["missing_star"]

 16      source_nums = numbers(bullet["before"])

 17      after_nums = numbers(bullet["after"])

 18      missing = [value for value in after_nums if value not in source_nums]

 19      if missing:

 20          unsupported.append({"source_id": bullet["source_id"], "numbers": missing})

文件：backend/orchestrator.py，第42—46行。设计意图：每次重写后重新生成信件、重算ATS并独立复核。

 42  for iteration in range(DAG["max_rewrites"] + 1):

 43      await invoke("optimizer_agent", "optimized", iteration)

 44      await invoke("coverletter_agent", "letter", iteration)

 45      await invoke("ats_agent", "ats", iteration)

 46      await invoke("reviewer_agent", "review", iteration)

文件：backend/orchestrator.py，第53—57行。设计意图：达到重试上限或结果停滞则要求补证，防止无限循环。

 53  if signature == previous or iteration == DAG["max_rewrites"]:

 54      reason = "已有证据无法继续提高指标；需用户补充材料，禁止补造技能与数字"

 55      data["feedback_history"].append({"iteration": iteration, "action": "stop_needs_input", "reason": reason})

 56      await self.bus.publish(run_id, "needs_input", message=reason)

 57      break

3.3 运行界面与交互

页面包括文件上传、JD、可选DeepSeek授权、七阶段进度、Before/After、ATS/量化/STAR、数字溯源、回灌及下载。完成后可从网页下载，或在Finder查看outputs/<run_id>/。

上传限制8MB，JD为20—15000字符，拒绝坏文档、加密PDF和无文字扫描件；需要先建立SSE再提交，否则409。单任务重复提交也被拒绝。completed表示指标通过，needs_input表示缺证据草稿，无出处数字/虚构片段/极限词硬失败阻止导出。

目前有开发环境真实HTTP和磁盘产物证据；尚无本人M1浏览器和Finder截图。不插入模拟界面。本人需补3张图：①Finder双击start.command及页面；②生成后指标与对照；③Finder打开outputs文件。


4 测试与验证

4.1 功能测试与结果

测试来自当前Apple Silicon开发机，全部使用本包Python3.12.16与本包依赖。标准库unittest共25项通过，0失败，原始输出见docs/test_output.txt。包含解析顺序、扫描/密码/坏文件拒绝、同义词、数字溯源、并发隔离、回灌、模型幻觉拦截、API顺序、损坏资产、原生依赖位置和Unix缓存路径等。

用bash start.command --no-browser实际启动服务，收到SSE connected后提交模拟简历，取得17条业务事件、7次Agent完成，游标回放和44489字节ZIP下载通过。重复启动复用同一目录实例，停止口令权限0600，独立停止后口令被清理。详细记录见docs/mac_verification.json。

完备模拟A的ATS11/11、量化5/5、STAR5/5，求职信334个非空白字符，无出处数字与极限词均为0。5条量化事实为2000条、12项、20%、5个、300条，均来自对应Bullet。它们是自建模拟测试数据，不是学生真实履历。

缺证据模拟B的ATS2/9、量化0/1、STAR0/1，信件332字符；一次回灌后因证据无改进停在needs_input。Docker/Linux等缺失技能未补写成已掌握。完备A的run_id为f4fa9a6e-d262-4036-a498-890a0de7f659，B为32ee9328-6af1-46f6-8f16-a9585de3b2f6；样例产物随源码docs/simulated_runs保存。

便携测试将Python整目录复制至含中文/空格的临时位置，实际导入docx、lxml.etree、pydantic_core、SQLite成功。媒体工具从空目录恢复并核验SHA256、执行-version及本地无声H264色块编码通过。这些验证不能替代用户M1 Finder、第二台Mac或真实在线API。

4.2 量化验收对照

| 验收指标 | 目标值 | 实测值 | 是否达标 |
| --- | --- | --- | --- |
| ATS（模拟A） | ≥70% | 11/11=100% | 是，限该样例 |
| 量化（模拟A） | ≥60% | 5/5=100% | 是，限该样例 |
| STAR（模拟A） | 完备样例100% | 5/5=100% | 是，规则口径 |
| 无出处数字 / 极限词 | 均为0 | 0 / 0 | 是，自动质检 |
| 信件非空白字符 | 300—400 | A为334；B为332 | 是，免责声明另计 |
| 回灌（模拟B） | 有记录且重写≤2 | 1次后停滞，needs_input | 机制通过；内容未达标 |
| 自动测试 | 全部通过 | 25/25 | 开发环境通过 |
| 真实HTTP/SSE | 7个Agent事件、回放、下载 | 7次完成；17事件；下载通过 | 开发环境通过 |
| M1 Finder / 异机 | 本人成功运行并留证 | 本人M1与异机待验证 | 未完成 |
| 真实截图 / 录屏 | ≥3张截图；系统录屏 | 尚未提供 | 未完成 |
| DeepSeek真实在线 | 匿名材料调用成功 | 无真实Key、未调用 | 待验证 |


5 开发过程与 AI 辅助

5.1 开发时间线与关键决策

目前只有2026-12-30这一次真实会话日期。用户先提出Windows项目与报告，随后要求Mac新目录与新仓库，确认M1及公开上传。Codex保留旧版，另建Mac原生便携环境，适配.command、端口、目录实例和缓存路径，执行自动与真实HTTP测试，重新整理文档报告。

首次迁移测试因jieba缓存仍指向Windows Lib/site-packages而触发FileNotFoundError，管线failed。定位到backend/resume_utils.py的extract_keywords，修正为Mac原生lib/python3.12/site-packages后完整复测通过。

后续本人需在真实发生日期记录M1 Finder启动、阅读修改代码、匿名在线测试、异机验证、截图和录屏。当前8_、10_、11_不足五个不同日期，不伪造补齐；Mac版亦不能自动替代课程指定Windows验收。

5.2 AI 工具辅助声明

源码、Mac适配、文档及报告由飞书Codex辅助生成、修改和验证。学生应独立理解、修改与复测，不将AI辅助成果声明为本人独立完成。当前没有本人修改代码、M1 Finder或异机操作证据。

未提供真实DeepSeek Key与网页版原始对话，没有真实在线成功结论；断网降级用mock ConnectError测试，应明确为模拟异常。在线求职信使用自由文本模式的功能已编写，不代表已完成真实线上验收。

10_和11_为真实状态与本次会话摘要，不能冒充CodeBuddy完整导出或五天记录。原课程私密材料及空模板不发布到新公开仓库，只有本项目代码、填好的报告和脱敏的自建模拟产物。


6 总结与反思

6.1 项目成果总结

本版形成独立Mac Apple Silicon工具，七Agent/SSE/SQLite/真实导出与有界回灌均可运行。25项测试通过，完备模拟达标，缺证据负例保留真实不足；随包解释器和扩展在重定位后运行，媒体恢复和编码通过。

代码可运行与课程最终材料齐全必须分开判断。本人M1 Finder双击、第二台Mac、至少三张真实截图、本人录屏、五个不同日期原始记录和部分封面信息仍待补齐。本版为补充Mac适配，不宣称完成Windows指定验收。

6.2 问题复盘与解决

踩坑一：backend/resume_utils.py::extract_keywords保留Windows缓存路径，在Mac首次测试报FileNotFoundError。改用runtime/python/lib/python3.12/site-packages/_jieba_cache，并新增回归测试；平台迁移须核对运行时真实目录。

踩坑二：Windows.exe与.pyd不能在ARM64 Mac运行。替换为CPython原生aarch64和Mac lxml/pydantic_core wheel，逐个核对导入位置均在本包，移到中文/空格目录复测；不能以开发机全局依赖掩盖缺包。

踩坑三：backend/store.py中SQLite连接上下文只管理事务，不自动关闭。显式finally close避免锁和资源泄漏，区分事务与连接生命周期。

踩坑四：backend/main.py SSE必须传gen()、同步subscribe不await。前端先connected后POST，真实live_test验证17事件、回放与下载，不能只看页面文字假定链路有效。

踩坑五：模型可能提出提升99%等虚构片段。OptimizerAgent只采纳同一Bullet原文连续片段，ReviewerAgent对照同一before核对数字，注入测试验证拒绝；提示词不能替代本地证据检查。

6.3 不足与未来改进

PDF多栏顺序、合并单元格、中文误切、STAR启发式仍有限制。SQL可按题目子串规则命中SQLite，不等于商业ATS评分。本人需核实事实、片段归类与所有建议。

后续优先可编辑关键词、STAR证据确认与本地清理；用匿名材料真实测试DeepSeek，并区分格式与事实核实。不能靠编造数字或复制JD技能提高分数。

就绪稿待本人补学院、教师、正式日期及M1/异机截图、系统录屏与跨日记录。课程平台要求若未获允许，应继续保留并验证原Windows版本，不把Mac测试写成Windows通过。


7 自查清单（对照评分标准）

| 检查项 | 是否完成 |
| --- | --- |
| 设计题目、学生信息填写完整 | 部分完成：学院、教师、正式日期待本人填 |
| 第1—6章内容齐全、无空项 | 已填写；本人证据缺项均明确说明 |
| SQLite库表结构已给出 | 已给出全部字段、主键及索引 |
| 关键代码已摘录并标注路径 | 已摘录6段并标注实际行号 |
| 含真实运行截图 / 测试结果 | 有开发环境测试；无本人M1截图 |
| 与10_ / 11_对话记录一致 | 如实声明；五个不同日期证据未补齐 |
| 已用本标准模板、提交为.doc | 沿用模板并生成真实DOC；提交前本人复核 |


源码位置：1_项目源码/（含runtime/）；仓库：https://github.com/xjr998/python-homework-mac

演示视频：12_开发演示视频.mp4，当前待本人录制；需展示双击启动与真实产物落盘。

对话记录：10_网页大模型对话记录.md、11_智能体IDE对话记录.md；当前不足五个真实日期。

