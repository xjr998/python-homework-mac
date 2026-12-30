# Q17 简历优化与求职信生成器（Mac Apple Silicon）

> 这是按用户要求另建的 macOS Apple Silicon（M1）适配版，保留原Windows项目。课程原始验收明确要求Windows启动与录屏，Mac版是补充适配，不能自动替代该验收；需以教师实际允许的提交平台为准。

为李舒（2026级人工智能1班，202623101277）的Q17建立的独立Mac适配版。代码、文档由Codex辅助实现，需本人理解、修改与复测，如实记录AI使用。

## 项目作用
上传文字PDF/DOCX和粘贴JD，七Agent串行完成解析、匹配、证据保留的STAR整理、300–400字求职信、真实ATS与复核回灌。输出Markdown/DOCX/TXT/JSON/ZIP。不会编造技能、将“负责”升级为“主导”或捏造百分比。缺少证据标【建议补充】并保留未达标结果。

## 部署方法
适用macOS 12及以上的Apple Silicon M1及后续ARM64 Mac，完整解压到可写位置。随包CPython3.12.16，第三方依赖在`runtime/python/lib/python3.12/site-packages/`；不使用系统Python、Homebrew、venv或Rosetta。原生扩展已实测导入，依赖精确版本见requirements-lock.txt，来源和许可证见runtime/licenses及runtime/ffmpeg。

FFmpeg/FFprobe实际版本6.0（上游release标签b6.1.1），仅用于本人录屏转码。8个本地小块带逐块/整体SHA256，启动时离线恢复到runtime/ffmpeg/bin。不需要联网下载，预留1GB空间。启动校验缺依赖时会报错，不自动联网或修改系统。

首次启动自动从backend/.env.example创建backend/.env（占位“大模型KEY”）；Key只在本机。公开仓库不含真实Key或个人真实简历。普通使用无需Key，无需网络。不要将日后生成的真实outputs/data/logs上传。

## 运行方式
双击`start.command`，Terminal启动并自动打开`http://127.0.0.1:8766`，保持窗口。退出双击`stop.command`或Ctrl+C。脚本用相对路径与LF，可在中文/空格目录使用。Git已保存执行位；若解压工具丢失执行位，从Terminal进入源码目录运行`bash start.command`。遵循macOS来源提示，不关闭系统安全机制。本项目未做Apple公证。

自检双击`selftest.command`；Terminal中可执行：
```bash
./runtime/python/bin/python3 tools/live_test.py
./runtime/python/bin/python3 tools/demo_pipeline.py
./runtime/python/bin/python3 tools/recompute_report.py outputs/实际run_id/ats_report.json
./runtime/python/bin/python3 launcher.py --port 8876 --no-browser
```
第一条需已启动服务；自建模拟运行记录可用第二条重新生成。日志在logs、SQLite在data/app.sqlite3、真实产物在outputs/<run_id>/。只监听127.0.0.1。应用ID q17-resume-mac与目录指纹防止误复用其他副本；停止口令0600且不外传。

## 使用方法
上传examples/resume_simulated.docx、填入模拟JD、不勾选在线、生成。前端先建立/api/events并收到connected，再POST /api/generate。查看进度、前后对照、证据和下载；在Finder直接核对outputs的真实文件。低证据样例为resume_needs_input.docx + jd_gap.txt，应停在needs_input并要求补材料。

ATS采用Unicode NFKC + casefold，公开同义词、位置、分子分母，只评最终展示的事实段。命中率=命中JD关键词数/冻结关键词总数；子串口径下SQL可命中SQLite，并非商业ATS。量化密度=含数量或指标单位的原文Bullet数/全部Bullet；日期和软件版本不算，目标≥60%。STAR完整率=四类均有原文片段的Bullet数/全部Bullet；只是启发式，需本人核实。求职信按非空白字符300–400计数，免责声明另附。极限词与无出处数字为硬拦截。最多两次重写，停滞提前停止，不为达分添加JD技能。

DeepSeek统一经backend/llm.py，只在配置Key且勾选后发送常见联系方式脱敏文本，超时60–120秒默认90，网络异常降级。STAR只采纳同一原文中的连续片段。在线求职信用自由文本模式生成，初检后仍标UNVERIFIED参考稿；最终可核实正文采用本地证据模板，不把模型语义当事实。

隐私与使用声明：文档解析、匹配、存储和导出本地完成；主动启用DeepSeek时匿名化文本才发送外部，自动脱敏不保证完全，应先手工检查。简历和结果存本机，涉及个人信息；不保证录用，【建议补充】需本人核实后投递。不处理人脸/证件/录音，不爬虫、不自动投递，无其他商业API。

## 未来扩展
优先增加可编辑关键词、STAR证据人工确认、PDF多栏顺序改进与本地数据清理。不引入向量库：只有一份JD与简历，真实子串更能复算；不引入OCR/翻译商业API，避免额外隐私和外部依赖。

## 踩坑与验证
Mac不能运行Windows的.exe或.pyd；运行时和lxml/pydantic_core已更换原生ARM64。jieba缓存不能继续指向Lib/site-packages，现用Unix lib路径。`.command`使用LF/执行位，路径全引用，目录指纹与口令防止误停。SQLite事务上下文不会自动关闭连接，Store显式close；SSE传gen()，同步subscribe不await，先connected后生成。

25项unittest通过。真实HTTP收取17条业务事件、7次Agent完成、断线游标回放与ZIP下载通过；完整样例ATS11/11、量化5/5、STAR5/5；缺证据样例ATS2/9、量化0/1、一次回灌后needs_input。原生Python及扩展复制到中文空格临时路径测试成功，媒体资产从空目录恢复并执行，H264无声测试色块只用于编码检查，不是演示视频。证据见docs/mac_verification.json和test_output.txt。

本次实际运行的是当前开发机Apple Silicon环境，不能声称用户本人M1或第二台Mac已经验证，也未操作Finder双击。真实在线API、至少3张本人截图、本人录屏、5个不同真实日期过程/对话、学院/指导教师/提交日期仍需本人补齐。文档保留真实状态，不伪造补全。设计报告.doc在上层，编辑版和在线文字版在docs/report。

## 演示口述准备
录屏时讲解Agent拆分可参照`1_项目源码/docs/Agent拆分口述稿.md`（从源码目录打开则为`docs/Agent拆分口述稿.md`）。包含主稿、追问解释、代码定位与真实录屏提示；用本人声音讲述，不代表视频已录完。时间点按9_说明在实际录制后填写。
