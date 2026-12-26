import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from weyear import app


class ApiTests(unittest.TestCase):
    """引导窗口背后的逻辑，不需要真的打开窗口。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        rows = "\n".join(f"小明,{i % 2},{datetime(2026, 5, 1, 10, i)},你好" for i in range(6))
        self.file = self.dir / "a.csv"
        self.file.write_text("会话,本人,时间,内容\n" + rows, encoding="utf-8")

    def run_job(self, **changes):
        with patch.object(app, "output_folder", return_value=self.dir / "out"):
            api = app.Api(self.file)
        source = api.init()["source"]
        options = {"year": 2026, "months": [1, 12], "modules": ["year"], "groups": True, "names": "name",
                   "source": source} | changes
        with patch.object(app, "output_folder", return_value=self.dir / "out"):
            self.assertTrue(api.start(options))
            for _ in range(200):
                if api.progress()["state"] != "running":
                    break
                time.sleep(.02)
        return api

    def test_success(self):
        api = self.run_job()
        self.assertEqual((api.progress()["state"], api.progress()["value"]), ("done", 1.0))
        self.assertTrue((self.dir / "out" / "WeYear_2026.html").exists())

    def test_grants_are_enforced_by_the_backend(self):
        with patch.object(app, "output_folder", return_value=self.dir / "out"), \
                patch.object(app, "generate", return_value=(None, None)) as run:
            api = app.Api(self.file)
            self.assertIsNone(api.init()["grants"])          # 首次使用要先询问
            options = {"year": 2026, "months": [1, 12], "modules": ["words", "topics"], "groups": True,
                       "names": "name", "source": "0"}
            api._run(options)                                # 即使界面被绕过，没同意就不读
            self.assertEqual((run.call_args.kwargs["read_text"], run.call_args.kwargs["use_model"]), (False, False))
            self.assertEqual(api.grant(False, True), {"text": False, "model": False})  # 模型以文字为前提
            api.grant(True, False)
            api._run(options)
            self.assertEqual((run.call_args.kwargs["read_text"], run.call_args.kwargs["use_model"]), (True, False))
            self.assertEqual(app.Api(self.file).init()["grants"], {"text": True, "model": False})  # 下次仍记得

    def test_closing_the_window_stops_and_cleans_up(self):
        import threading
        inside, cleaned = threading.Event(), []

        def slow(*_a, progress, **_k):
            try:
                inside.set()
                while True:
                    progress(.4, "打开记忆")
                    time.sleep(.01)
            finally:
                cleaned.append(True)      # 收尾工作做完了
        with patch.object(app, "generate", side_effect=slow):
            api = app.Api(self.file)
            api.start({"year": 2026, "months": [1, 12], "modules": ["year"], "groups": True, "names": "name",
                       "source": api.init()["source"]})
            self.assertTrue(inside.wait(5))
            api._shutdown()
        self.assertEqual((cleaned, api._worker.is_alive()), ([True], False))

    def test_unexpected_error_log_has_no_chat_content(self):
        with patch.object(app, "output_folder", return_value=self.dir / "out"):
            api = app.Api(self.file)
            with patch.object(app, "generate", side_effect=RuntimeError("聊天里的一句话")):
                api._run({"year": 2026, "months": [1, 12], "modules": ["year"], "groups": True, "names": "name",
                          "source": api.init()["source"]})
            log = (self.dir / "out" / "错误记录.txt").read_text(encoding="utf-8")
        self.assertIn("RuntimeError", log)
        self.assertNotIn("聊天里的一句话", log + api.progress()["error"])

    def test_asks_who_you_are_then_continues(self):
        self.file.write_text("会话,发送者,时间,内容\n" + "\n".join(
            f"同学群,{n},2026-05-01 10:0{i},你好" for i, n in enumerate(["小明", "小红", "阿岳", "小红"])), encoding="utf-8")
        api = self.run_job()
        self.assertEqual((api.progress()["state"], sorted(api.progress()["names"])), ("who", ["小明", "小红", "阿岳"]))
        self.assertEqual(self.run_job(me="小红").progress()["state"], "done")

    def test_errors_reach_the_window(self):
        self.assertIn("2020", self.run_job(year=2020).progress()["error"])
        self.assertIn("没有聊天消息", self.run_job(months=[1, 2]).progress()["error"])
        self.assertIn("没有找到聊天记录", self.run_job(source="").progress()["error"])
        self.assertIn("至少选择一个", self.run_job(modules=[]).progress()["error"])


if __name__ == "__main__":
    unittest.main()
