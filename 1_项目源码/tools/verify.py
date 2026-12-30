"""离线校验原生ARM64随包环境；失败不更改系统、不自动联网。"""
import importlib
import json
import platform
import subprocess
import sys
from pathlib import Path
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
runtime = (root / "runtime/python").resolve()
modules = ["fastapi", "uvicorn", "multipart", "pypdf", "docx", "jieba", "httpx", "sqlite3", "lxml.etree", "pydantic_core"]

def main():
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise RuntimeError("This package requires native Apple Silicon macOS (M1/M2/M3/M4 or later).")
    if not Path(sys.executable).resolve().is_relative_to(runtime):
        raise RuntimeError("Use the bundled runtime/python/bin/python3.")
    locations = {}
    for name in modules:
        module = importlib.import_module(name)
        origin = Path(module.__file__).resolve()
        if not origin.is_relative_to(runtime):
            raise RuntimeError("Dependency outside bundled runtime: " + name)
        locations[name] = str(origin.relative_to(root))
    from tools.ensure_ffmpeg import ensure
    ensure(root)
    folder = root / "runtime/ffmpeg"
    import hashlib
    manifest = json.loads((folder / "payload_manifest.json").read_text())
    for name, entry in manifest.items():
        binary = folder / "bin" / name
        if hashlib.sha256(binary.read_bytes()).hexdigest() != entry["sha256"]:
            raise RuntimeError("Media binary checksum mismatch: " + name)
        result = subprocess.run([str(binary), "-version"], capture_output=True, text=True, timeout=15, check=True)
        print(result.stdout.splitlines()[0])
    env = root / "backend/.env"
    if not env.exists():
        env.write_text((root / "backend/.env.example").read_text(), encoding="utf-8")
        env.chmod(0o600)
    print(json.dumps({"python": platform.python_version(), "architecture": platform.machine(), "modules": locations}, ensure_ascii=False, indent=2))
    print("Bundled Mac runtime ready. No network used.")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Runtime check failed: " + str(exc))
        print("Keep the complete extracted directory; see README.md.")
        sys.exit(1)
