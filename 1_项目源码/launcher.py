"""macOS Apple Silicon 本地启动器，实例隔离，保持系统环境不变。"""
import argparse
import hashlib
import json
import logging
import os
import secrets
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from backend.config import APP_ID, DEFAULT_PORT
INSTANCE = hashlib.sha256(str(ROOT).encode()).hexdigest()[:20]


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--no-browser", action="store_true")
    args.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = args.parse_args()
    if not 1024 <= args.port <= 65535:
        raise SystemExit("Port must be 1024–65535")
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True, mode=0o700)
    logs.chmod(0o700)
    (logs / "pyexe.txt").write_text(sys.executable, encoding="utf-8")
    url = f"http://127.0.0.1:{args.port}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", args.port))
    except OSError:
        try:
            with opener.open(url + "/api/health", timeout=3) as response:
                data = json.load(response)
            if data.get("app") == APP_ID and data.get("instance") == INSTANCE:
                print("This project is already running: " + url)
                if not args.no_browser:
                    webbrowser.open(url)
                return
        except Exception:
            pass
        raise SystemExit(f"Port {args.port} is occupied by another instance. Use --port or close that instance.")
    import uvicorn
    from backend.main import app
    token = secrets.token_urlsafe(32)
    token_file = logs / "server.token"
    fd = os.open(token_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as stream:
        stream.write(token)
    metadata = logs / "server.json"
    metadata.write_text(json.dumps({"pid": os.getpid(), "port": args.port,
                                   "app": APP_ID, "instance": INSTANCE}), encoding="utf-8")
    app.state.stop_token, app.state.instance = token, INSTANCE
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.port,
                                          access_log=False, log_level="info"))
    app.state.server = server
    handler = logging.FileHandler(logs / "app.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.getLogger("uvicorn.error").addHandler(handler)

    def ready():
        for _ in range(100):
            if server.started:
                (logs / "health.txt").write_text("ok " + url, encoding="ascii")
                if not args.no_browser:
                    webbrowser.open(url)
                return
            time.sleep(0.1)
    threading.Thread(target=ready, daemon=True).start()
    print("Q17 Mac Resume Studio: " + url, flush=True)
    print("Keep Terminal open. Ctrl+C or stop.command stops this project.", flush=True)
    try:
        server.run()
    finally:
        token_file.unlink(missing_ok=True)
        metadata.unlink(missing_ok=True)

if __name__ == "__main__":
    main()
