"""只停止同目录同实例，不通过进程名批量杀进程。"""
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path
root = Path(__file__).resolve().parent.parent
try:
    metadata = json.loads((root / "logs/server.json").read_text(encoding="utf-8"))
    instance = hashlib.sha256(str(root).encode()).hexdigest()[:20]
    if metadata.get("app") != "q17-resume-mac" or metadata.get("instance") != instance:
        raise ValueError("Different project instance")
    port = metadata["port"]
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("Invalid port")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url = f"http://127.0.0.1:{port}"
    with opener.open(url + "/api/health", timeout=3) as response:
        health = json.load(response)
    if health.get("app") != metadata["app"] or health.get("instance") != instance:
        raise ValueError("Server identity mismatch")
    token = (root / "logs/server.token").read_text(encoding="ascii").strip()
    request = urllib.request.Request(url + "/api/stop",
        data=urllib.parse.urlencode({"token": token}).encode("ascii"), method="POST")
    with opener.open(request, timeout=5):
        print("Q17 Mac server is stopping.")
except FileNotFoundError:
    print("No running instance found in this project.")
except Exception as exc:
    print("Could not stop this instance: " + type(exc).__name__)
    print("Use Ctrl+C in its original Terminal window.")
    sys.exit(1)
