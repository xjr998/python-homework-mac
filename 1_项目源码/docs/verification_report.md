# Mac开发验证报告

执行环境：macOS26.7.3 arm64，本包CPython3.12.16，依赖来源检查均在runtime，pip check通过；25项unittest通过。

真实bash start.command --no-browser启动、SSE connected前置、17条业务事件、7次Agent完成、事件游标回放及44489字节ZIP下载通过；重复启动复用同目录；0600停止口令与独立停止、清理通过。

Python整目录复制到含中文和空格的新路径后，docx/lxml/pydantic_core/SQLite可导入。8块媒体资产在空目录校验恢复，原生ffmpeg/ffprobe6.0可执行，无声H264色块测试通过（不是学生录屏）。

模拟A：ATS11/11、量化5/5、STAR5/5、信件334字符；模拟B：ATS2/9、量化0/1、STAR0/1、信件332字符，一次回灌后停止。docs/simulated_runs中保存真实模拟产物，可用tools/recompute_report.py独立复算。

Mac报告沿用用户标准模板1–7章、7个原生表格与实际代码行号。真实OLE DOC文本回转与DOCX正文一致，10页本地分页逐页检查；这不代表在Microsoft Word或本人Mac上验收。

限制：无本人M1 Finder双击、第二台Mac、三张本人运行截图、本人录屏、真实DeepSeek线上成功或五天过程证据。封面学院/指导教师/日期待本人补。Mac不能自动替代课程Windows验收。
