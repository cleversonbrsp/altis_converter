import json
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "altis"))

import engine  # noqa: E402
from server import create_app  # noqa: E402


def ffprobe_streams(path: Path) -> list:
    out = subprocess.run(
        [engine.tool("ffprobe"), "-v", "error", "-show_entries",
         "stream=codec_name,codec_type,width,height", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(out)["streams"]


class NamesTest(unittest.TestCase):
    def test_safe_name(self):
        self.assertEqual(engine.safe_name("12 - The Doors - Hello, I Love You!"),
                         "the_doors_hello_i_love_you")
        self.assertEqual(engine.safe_name("Zé Ramalho - Beira-Mar (Acústico)"),
                         "ze_ramalho_beira_mar_acustico")
        self.assertEqual(engine.safe_name("2020"), "video")

    def test_collisions_and_source_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "a.mp4"
            src.write_bytes(b"x")
            out = engine.output_path(src, "", root, ".mp4", False, set())
            self.assertEqual(out.name, "a (2).mp4")
            taken = {engine.os.path.normcase(str(root / "x" / "a.mp4"))}
            out = engine.output_path(src, "x", root, ".mp4", True, taken)
            self.assertEqual(out.name, "a_b.mp4")


class ApiGuardTest(unittest.TestCase):
    def setUp(self):
        self.client = create_app(engine.Converter(), 5057, token="t").test_client()

    def test_token_and_host_are_required(self):
        url = "http://127.0.0.1:5057/api/state"
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(url, headers={"X-Token": "t"}).status_code, 200)
        self.assertEqual(self.client.get("http://evil.example:5057/").status_code, 403)

    def test_page_renders(self):
        page = self.client.get("http://127.0.0.1:5057/")
        self.assertIn("Corolla 2016", page.get_data(as_text=True))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "sem ffmpeg")
class ConversionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.folder = cls.root / "Meus Vídeos"
        cls.folder.mkdir()
        for name in ("clip um.mkv", "clip dois.avi"):
            subprocess.run(
                ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=641x361:rate=30:duration=1",
                 "-f", "lavfi", "-i", "sine=duration=1", "-c:v", "mpeg4", "-c:a", "mp2",
                 str(cls.folder / name)],
                check=True,
            )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def convert(self, preset: str, **options) -> list:
        converter = engine.Converter()
        self.assertEqual(converter.add([str(self.folder)]), 2)
        converter.start(preset, str(self.root / "out" / preset), **options)
        deadline = time.monotonic() + 120
        while converter.running and time.monotonic() < deadline:
            time.sleep(0.1)
        return converter.snapshot()["jobs"]

    def test_every_preset(self):
        for preset in engine.PRESETS:
            with self.subTest(preset=preset):
                for job in self.convert(preset):
                    self.assertEqual(job["status"], "done", job["error"])

    def test_corolla_profile_and_resume(self):
        jobs = self.convert("corolla", safe=True)
        out = Path(jobs[0]["out"])
        self.assertEqual(out.parent.name, "meus_videos")
        video = next(s for s in ffprobe_streams(out) if s["codec_type"] == "video")
        self.assertEqual((video["codec_name"], video["width"], video["height"]), ("mpeg4", 320, 240))
        self.assertTrue(all(j["status"] == "skipped" for j in self.convert("corolla", safe=True)))
        self.assertFalse(list(out.parent.glob("*.part")))

    def test_broken_file_reports_error(self):
        bad = self.root / "ruim.mp4"
        bad.write_bytes(b"nao e video")
        converter = engine.Converter()
        converter.add([str(bad)])
        converter.start("mp4", str(self.root / "bad_out"))
        while converter.running:
            time.sleep(0.1)
        job = converter.snapshot()["jobs"][0]
        self.assertEqual(job["status"], "error")
        self.assertFalse(list((self.root / "bad_out").iterdir()))


if __name__ == "__main__":
    unittest.main()
