import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from tools.ensure_ffmpeg import payload_path


class RuntimePartsTests(unittest.TestCase):
    def prepare(self, root):
        folder = Path(root)
        (folder / "payload_parts").mkdir()
        blocks = [b"sample", b" portable archive"]
        files = []
        for index, block in enumerate(blocks):
            name = f"part-{index:03d}.bin"
            (folder / "payload_parts" / name).write_bytes(block)
            files.append({"name": name, "bytes": len(block), "sha256": hashlib.sha256(block).hexdigest()})
        (folder / "payload_parts.json").write_text(json.dumps({"files": files, "sha256": hashlib.sha256(b"".join(blocks)).hexdigest()}))
        return folder, b"".join(blocks)

    def test_reassemble_and_remove_temporary_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            folder, expected = self.prepare(temp)
            with payload_path(folder) as path:
                self.assertEqual(path.read_bytes(), expected)
                merged = path
            self.assertFalse(merged.exists())

    def test_corrupted_part_is_rejected_and_temporary_cleaned(self):
        with tempfile.TemporaryDirectory() as temp:
            folder, _ = self.prepare(temp)
            (folder / "payload_parts/part-000.bin").write_bytes(b"tamper")
            with self.assertRaisesRegex(ValueError, "checksum"):
                with payload_path(folder):
                    self.fail("Corrupted input was accepted")
            self.assertEqual(list(folder.glob("*.tar.xz")), [])
