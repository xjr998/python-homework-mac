"""从随包压缩资产恢复FFmpeg；不联网、不调用系统Python、不改变系统配置。"""
import hashlib
import json
import tarfile
import tempfile
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def payload_path(folder):
    direct = folder / "ffmpeg_payload.tar.xz"
    if direct.is_file():
        yield direct
        return
    parts = json.loads((folder / "payload_parts.json").read_text(encoding="utf-8"))
    if not parts["files"] or sum(item["bytes"] for item in parts["files"]) > 150 * 1024 * 1024:
        raise ValueError("Invalid FFmpeg archive parts")
    temporary = None
    try:
        whole = hashlib.sha256()
        with tempfile.NamedTemporaryFile(dir=folder, suffix=".tar.xz", delete=False) as output:
            temporary = Path(output.name)
            for index, item in enumerate(parts["files"]):
                expected = f"part-{index:03d}.bin"
                if item["name"] != expected:
                    raise ValueError("Invalid FFmpeg part name")
                path = folder / "payload_parts" / expected
                if path.stat().st_size != item["bytes"]:
                    raise ValueError("Incomplete FFmpeg archive part")
                digest = hashlib.sha256()
                with path.open("rb") as source:
                    while block := source.read(1024 * 1024):
                        whole.update(block); digest.update(block); output.write(block)
                if digest.hexdigest() != item["sha256"]:
                    raise ValueError("FFmpeg archive part checksum mismatch")
        if whole.hexdigest() != parts["sha256"]:
            raise ValueError("FFmpeg archive checksum mismatch")
        yield temporary
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def ensure(root):
    folder = Path(root) / "runtime/ffmpeg"
    manifest = json.loads((folder / "payload_manifest.json").read_text(encoding="utf-8"))
    names = {"ffmpeg", "ffprobe"}
    if set(manifest) != names:
        raise ValueError("Invalid FFmpeg manifest")
    target = folder / "bin"
    target.mkdir(exist_ok=True)
    if all((target / name).is_file() for name in names):
        return
    print("Restoring bundled FFmpeg binaries. No download is needed.")
    with payload_path(folder) as payload, tarfile.open(payload, "r:xz") as archive:
        members = archive.getmembers()
        if {m.name for m in members} != names or len(members) != 2:
            raise ValueError("Invalid FFmpeg payload entries")
        for name in sorted(names):
            member = archive.getmember(name)
            info = manifest[name]
            if not member.isfile() or member.size != info["bytes"] or member.size > 150 * 1024 * 1024:
                raise ValueError("Invalid FFmpeg payload size")
            digest = hashlib.sha256()
            temporary = None
            try:
                with archive.extractfile(member) as source, tempfile.NamedTemporaryFile(dir=target, suffix=".partial", delete=False) as output:
                    temporary = Path(output.name)
                    while block := source.read(1024 * 1024):
                        digest.update(block)
                        output.write(block)
                if digest.hexdigest() != info["sha256"]:
                    raise ValueError("FFmpeg payload checksum mismatch")
                temporary.chmod(0o755)
                temporary.replace(target / name)
                temporary = None
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
    print("Bundled FFmpeg binaries restored and SHA256 verified.")
