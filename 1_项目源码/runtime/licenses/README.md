# 运行时来源

Python：Astral python-build-standalone，20261215，CPython3.12.16，aarch64-apple-darwin install_only_stripped；来源与SHA256见python-release.json，Python自身LICENSE.txt随runtime/python/lib/python3.12保留。

第三方Python包版本见requirements-lock.txt，许可证/元数据在各包.dist-info目录。FFmpeg/FFprobe来自eugeneware/ffmpeg-static b6.1.1的darwin-arm64资产，实际二进制-version为6.0；来源、压缩包SHA256、许可证在runtime/ffmpeg。工具使用GPL组件，原始配置可用-version查看，对应源代码来源见上游发布README与ffmpeg.org，保留许可证。

这些运行时只用于本地开源工具运行，不包含DeepSeek凭据。未做Apple公证；不关闭Gatekeeper，不修改系统安全设置。
