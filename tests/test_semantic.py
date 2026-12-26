import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from weyear import semantic
from weyear.loader import Msg


@unittest.skipUnless(semantic.available(), "未安装 onnxruntime")
class SemanticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.encoder = semantic.Encoder()

    def test_topics_and_moods(self):
        topic = semantic.Classifier(self.encoder, semantic.TOPICS, semantic.IDLE)
        mood = semantic.Classifier(self.encoder, semantic.MOODS, semantic.CALM)
        self.assertEqual(topic(self.encoder(["周五要给老板汇报", "雪下得好大", "腰疼坐不住", "嗯呢"])),
                         ["工作", "天气", "健康", None])
        self.assertEqual(mood(self.encoder(["笑到肚子疼", "离别总是难受", "三点半"])), ["开心", "难过", None])

    def test_understand_counts_only(self):
        lines = ["外面下雨了", "今天好热"] * 40 + ["太开心了", "气死我了", "开心死了"] * 30
        rows = [(Msg("c", "小明", False, True, 0, "文字", t), datetime(2026, 3, 1, 10)) for t in lines]
        r = semantic.understand(rows, lambda c: "好友 1")
        self.assertEqual(r["topics"]["rank"][0][:2], ["天气", 80])
        self.assertEqual(r["moods"]["bright"], 67)      # 60 句开心，30 句生气
        self.assertEqual(r["moods"]["months"][2], 67)
        self.assertNotIn("下雨", str(r))                 # 结果里没有原文
        self.assertIsNone(semantic.understand(rows[:50], str))  # 太少就不下结论

    def test_context_faces_and_plain_talk(self):
        chat = lambda i, text: (Msg("c", "小明", False, True, 0, "文字", text), datetime(2026, 3, 1, 10, 0, i))
        rows = [chat(i, t) for i, t in enumerate(["今晚打游戏吗", "这局又输了", "我换个打法试试", "好的"])]
        self.assertEqual(semantic.label_topics(rows)[2:], ["娱乐", None])  # 前后都在聊游戏；“好的”仍不算
        self.assertEqual([semantic.face_mood(t) for t in ("[流泪]", "行吧[发怒]", "哈哈哈哈哈", "[捂脸]", "行吧")],
                         ["难过", "生气", "开心", None, None])
        mood = semantic.Classifier(self.encoder, semantic.MOODS, semantic.CALM)
        self.assertEqual(mood(self.encoder(["披萨怎么样", "会议室在几楼", "快递放门口"])), [None] * 3)


if __name__ == "__main__":
    unittest.main()
