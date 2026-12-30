# Agent拆分口述稿与录屏提示

这是可供本人理解、改写后口述的说明稿，按当前真实代码撰写，不是已完成的录音或演示证据。请用自己的声音解释，不能把本稿当作独立开发证明。下列时长为计划，录制后用实际时间替换9_说明。

## 约2–3分钟口述稿

“这个项目接收一份简历和一个岗位JD，输出优化简历、求职信和可复算的匹配报告。流程按职责分成七个Agent。

第一个是简历解析，用pypdf和python-docx提取文字，分出教育、经历、技能和项目，给经历编号。第二个是JD解析，整理岗位要求、职责与关键词，先固定评分的分母。第三个是亮点匹配，把简历原文和岗位逐项对照，给出已有证据和差距。

第四个是优化Agent，利用前面的证据整理STAR：情境、任务、行动和结果。数字必须来自同一条原文；没有的只标建议补充，不能编造。第五个是求职信Agent，结合匹配点组织300到400字信件，在线请求使用自由文本；在线稿仍作为未核实参考，最终可核实信件使用本地证据模板。

第六个ATS Agent实际检查关键词是否出现在最终简历事实段，按命中数除以总数计算，支持大小写和固定同义词归一。第七个复核Agent独立检查量化、STAR、数字出处和极限词。

采用串行是因为下一步依赖上一步结果。各Agent不互相导入，由编排器传递payload，EventBus按run_id发布进度，网页通过SSE接收，SQLite记录每轮结果。复核不足会回灌给优化Agent，最多重写两次，停滞就要求补真实材料。这次我会打开outputs目录展示文件，证明结果确实落盘。”

这段内容应先理解再用自己的话说。最后一句只有在录屏中实际打开outputs时再说，不要把计划动作说成已做。

## 需要展开时的补充讲解

**为什么不合成一个大Agent？** 解析、匹配、整理、评分和复核的依据不同。拆开可以看到哪一步失败，单独保存结果，也能让复核检查生成步骤，而不是只让模型自己宣布合格。七个职责是代码模块，不代表启动七个独立服务进程。

**为什么串行而不是全部并行？** 当前编排器按parser→jd→highlight→optimizer→coverletter→ats→reviewer执行。经历匹配需要简历与JD，改写需要匹配证据，ATS需要最终事实文本；这些依赖决定本版串行。并发隔离是不同run之间的能力，不等于单个run里的七步同时执行。

**payload和EventBus各做什么？** Orchestrator把字典payload交给每个Agent；BaseAgent统一发布阶段开始/完成事件并保存结果。EventBus负责通知，SQLite保存持久事件，SSE按run_id/seq回放。不是Agent之间互相import，也不是声称所有字段只靠队列自动传递。

**回灌怎样证明？** 打开低证据模拟任务的run_summary.json或页面feedback_history：第一轮rewrite，缺失Docker/Linux等不能伪写，结果不变后stop_needs_input。最多两次重写是上限，不是必须重复两次。完整样例accept有“指标全部通过，无需回灌”的理由。

**ATS是不是让模型估分？** 不是。ats_report.json公开每个词、同义词、位置、分子分母和实际计分文本。执行tools/recompute_report.py可独立复算。建议、JD、免责声明不参与得分；子串规则下SQL可命中SQLite，不等于商业ATS。

**STAR和量化怎样避免编造？** S/T/A/R片段必须来自同一原文Bullet的连续片段，缺项只标建议。含年份或软件版本不算量化。复核逐条对照before/after的数字，不能借用另一条经历的数字。模拟完备样例的5条数字可抽查，但不是学生本人真实履历。

**模型和隐私边界是什么？** 无Key可本地运行。主动勾选且配置本地.env后才发送经过常见联系方式脱敏的文本到DeepSeek；仍要手工匿名化。实际解析、算分、记录和导出在本机。未完成真实Key在线测试，不能在视频里声称线上成功。

## 录屏时可指向的真实代码

| 讲解点 | 文件与入口 | 要在画面中展示什么 |
|---|---|---|
| 七个职责及串行 | backend/orchestrator.py：DAG与run | 七节点、六条前向依赖与有界回灌 |
| Agent统一契约 | backend/agents/base.py：BaseAgent | run(payload)、阶段事件与每轮保存 |
| 简历与JD | agents/resume_parser_agent.py、jd_agent.py | 文档提取、分段、冻结词表 |
| 匹配与整理 | agents/highlight_agent.py、optimizer_agent.py | 匹配证据、原文片段与缺项建议 |
| 求职信 | agents/coverletter_agent.py、backend/llm.py | 自由文本请求、未核实参考与本地正文 |
| 真实ATS | agents/ats_agent.py、tools/recompute_report.py | aliases真实子串与独立复算 |
| 独立复核 | agents/reviewer_agent.py | 数字、量化、STAR和极限词 |
| 事件和落盘 | backend/event_bus.py、main.py、store.py、exporter.py | run_id隔离、SSE、SQLite、outputs文件 |

表中agents/均相对于backend/。不要滚动整份代码凑时长，挑关键函数配合结果讲解。

## 拍摄顺序与真实性检查

1. 用Shift+Command+5或QuickTime选择录屏范围与麦克风；先录几秒回放，确认能听见本人说话。
2. 展示项目目录，实际双击start.command；若只能bash启动，说明实际操作，不将其写为Finder双击通过。
3. 用自建模拟材料生成一次，边看进度边说明七个职责；演示一次缺证据回灌。
4. 在Finder打开本次outputs/run_id，实际打开DOCX、TXT与JSON，结合口述稿末句展示真实落盘。
5. 转码后播放检查人声、清晰度与大小≤200MB。按实际完成视频修正9_演示视频说明中的时间点。

当前没有代录人声或生成假视频。课程原始要求Windows录屏，本Mac版的录制流程是用户要求的补充适配，是否可替代须以实际教学允许为准。
