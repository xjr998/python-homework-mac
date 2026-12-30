from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = ROOT / "outputs"
DB_PATH = ROOT / "data" / "app.sqlite3"
DISCLAIMER = (
    "隐私与使用声明：文件解析、关键词匹配、SQLite记录和产物导出均在本机完成。"
    "仅在你主动勾选使用DeepSeek并配置backend/.env后，去除常见联系方式的文本才会发送到DeepSeek官方文本API；"
    "自动脱敏无法识别全部身份信息，请先手工匿名化。简历和报告仅供修改参考，不保证录用；"
    "【建议补充】不是事实，核实或删除后才能投递。"
)
MAX_UPLOAD = 8 * 1024 * 1024

APP_ID = "q17-resume-mac"
DEFAULT_PORT = 8766
