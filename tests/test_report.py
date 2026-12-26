import csv
import json
import sys
import tempfile
import unittest
from datetime import datetime
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from make_demo import FRIENDS, GROUPS, build
from weyear import insights
from weyear.analyze import ALL_YEARS, analyze
from weyear.loader import LoadError, load
from weyear.loader import Msg
from weyear.names import hide, initials
from weyear.words import length, tokens
from weyear.pipeline import generate, render


class Tests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def test_totals(self):
        build(self.dir)
        msgs = load(self.dir)
        nonsys = [m for m in msgs if m.kind != "系统"]
        s = analyze(msgs, 2026)
        self.assertEqual(s["sent"], sum(m.me for m in nonsys))
        self.assertEqual(s["sent"] + s["recvPrivate"] + s["recvGroup"], len(nonsys))
        for key in ("hours", "weekday", "daily"):
            self.assertEqual(sum(s[key].values() if isinstance(s[key], dict) else s[key]), s["sent"])
        self.assertEqual(sum(sum(r) for r in s["grid"]), s["sent"])
        self.assertIn("火锅", dict(s["words"]))
        for key in ("voiceCount", "callSecs", "recalls", "pats"):
            self.assertGreater(s[key], 0, key)
        self.assertGreater(s["redSent"] + s["redRecv"], 0)
        self.assertTrue(s["highlights"]["warmest"])
        self.assertGreaterEqual(s["highlights"]["fastest"]["myReply"], 0)

    def test_anonymous_and_escape(self):
        build(self.dir)
        msgs = load(self.dir)
        html = render(analyze(msgs, 2026, show_names="initial"))
        for name in ("周小满", "一家人", "大学室友老韩"):
            self.assertNotIn(name, html)
        self.assertNotIn("读书会<b>", render(analyze(msgs, 2026)))
        self.assertIn("default-src 'none'", html)
        self.assertNotRegex(html, r"<(?:script|link|img)[^>]+(?:src|href)=[\"']https?://")

    def test_exact_numbers(self):
        f = self.dir / "小明.csv"
        with open(f, "w", encoding="utf-8-sig", newline="") as h:
            w = csv.writer(h)
            w.writerow(["ChatId", "Type", "IsMe", "Time", "Content", "ChatName"])
            for t, me, text in [(datetime(2026, 5, 1, 10, 0), 0, "在吗"), (datetime(2026, 5, 1, 10, 2), 1, "在？\n哈哈"),
                                (datetime(2026, 5, 2, 3, 30), 1, "睡不着！"), (datetime(2025, 5, 2), 1, "去年")]:
                w.writerow(["x", "文字", me, int(t.timestamp()), text, "小明"])
        s = analyze(load(f), 2026)
        self.assertEqual((s["sent"], s["recvPrivate"], s["streak"], s["laugh"]), (2, 1, 2, 1))
        self.assertEqual((s["questions"], s["exclaims"]), (1, 1))
        self.assertEqual(s["latest"], "2026-05-02T03:30")
        p = s["people"][0]
        self.assertEqual((p["name"], p["days"], p["myStart"], p["myReply"]), ("小明", 2, 50, 120))

    def _csv(self, rows, name="小明", chat="x"):
        """rows: (时间, 是否本人, 内容)"""
        with open(self.dir / f"{chat}.csv", "w", encoding="utf-8-sig", newline="") as h:
            w = csv.writer(h)
            w.writerow(["ChatId", "Type", "IsMe", "Time", "Content", "ChatName"])
            for t, me, text in rows:
                w.writerow([chat, "文字", me, int(t.timestamp()), text, name])

    def test_insight_numbers(self):
        d = lambda *a: datetime(2026, *a)
        self._csv([(d(3, 1, 10, 0), 1, "早安"), (d(3, 1, 10, 0, 30), 0, "早"), (d(3, 1, 10, 10), 1, "谢谢"),
                   (d(3, 1, 12, 0), 1, "在吗"),                                   # 无回音
                   (d(6, 1, 9, 0), 0, "好久不见"), (d(6, 1, 9, 1), 1, "哈哈哈")])
        s = analyze(load(self.dir), 2026)
        q = s["sessions"]
        self.assertEqual((q["count"], q["single"], q["sizes"][0], q["myOpen"], q["myClose"]), (2, 1, 2, 50, 100))
        # 我的回复：570 秒、60 秒；对方：30 秒
        self.assertEqual((s["replies"]["mine"], s["replies"]["theirs"]), ([0, 1, 1, 0, 0], [1, 0, 0, 0, 0]))
        self.assertEqual({p["name"]: p["n"] for p in s["phrases"]}, {"早安": 1, "谢谢": 1})
        self.assertEqual(s["circles"]["effective"], 1.0)
        # 样本不足时不下结论
        self.assertIsNone(s["spans"])
        self.assertIsNone(s["portrait"])
        self.assertIsNone(s["compare"])

    def test_reunion_new_friend_and_compare(self):
        old = [(datetime(2025, 1, 1 + i, 9), i % 2, "嗨") for i in range(20)]
        self._csv(old + [(datetime(2026, 1, 1, 9), 1, "嗨")] + [(datetime(2026, 5, 1, 9, i), i % 2, "嗨") for i in range(12)])
        self._csv([(datetime(2026, 4, 1, 9, i), i % 2, "嗨") for i in range(10)], "新人", "new")
        s = analyze(load(self.dir), 2026)
        a = s["arrivals"]
        self.assertEqual([(x["name"], x["day"]) for x in a["fresh"]], [("新人", "2026-04-01")])
        # 跨年那段中断后只说了 1 句，不算重逢；年内 120 天那段之后真的聊了起来
        self.assertEqual([(x["days"], x["n"]) for x in a["back"]], [(120, 12)])
        self.assertEqual((s["compare"]["last"]["sent"], s["compare"]["now"]["sent"]), (10, 12))

    def test_hidden_names_cover_every_insight(self):
        build(self.dir, showcase=True)
        msgs = load(self.dir)
        for mode, want in {"name-last": "周小*", "name-first": "周**", "initial": "ZXM", "initial-last": "ZX*",
                           "initial-first": "Z**", "hidden": "***"}.items():
            s = analyze(msgs, 2026, show_names=mode)
            text = json.dumps(s, ensure_ascii=False)
            for name in (*FRIENDS.values(), *GROUPS.values()):
                if name != "Mia":
                    self.assertNotIn(name, text)
            self.assertEqual(s["short"], {})
            self.assertEqual(s["people"][0]["name"], want)
        self.assertEqual(analyze(msgs, 2026)["short"]["周小满"], ["周小满", "ZXM"])

    def test_initials(self):
        for name, want in {"沈知意": "SZY", "妈妈": "MM", "Leo": "LEO", "刘一鸣": "LYM", "龙": "L", "吕布": "LB", "曾一鸣": "ZYM", "单小姐": "SXJ", "简单": "JD",
                           "徒步搭子阿岳": "TBDZ", "Amy Wong": "AMY", "小明@公司": "XM", "🌙月亮": "YL", "wang.lei": "WANG", "🌙🌙": "***", "阿K": "AK"}.items():
            self.assertEqual(initials(name), want, name)
        for name, want in {"沈知意": "S**", "妈妈": "M*", "徒步搭子阿岳": "T***", "Leo": "L**", "🌙🌙": "***"}.items():
            self.assertEqual(hide(name, "initial-first"), want, name)
        for name, want in {"沈知意": "沈知*", "妈妈": "妈*", "徒步搭子阿岳": "徒步搭*", "刘": "刘*", "小明@公司": "小*", "@@": "***"}.items():
            self.assertEqual(hide(name, "name-last"), want, name)

    def test_fun_numbers(self):
        d = lambda *a: datetime(2026, *a)
        # 情人节：同一分钟说了一样的话；十分钟内 12 条
        rows = [(d(2, 14, 20, 0, i * 5), i % 2, "想吃火锅" if i < 2 else f"第{i}句") for i in range(12)]
        self._csv(rows + [(d(8, 1, 9, 0), 1, "火锅火锅火锅火锅火锅火锅火锅火锅火锅火锅")])
        s = analyze(load(self.dir), 2026)
        self.assertEqual((s["burst"]["n"], s["unison"]["total"], s["hanzi"]["n"]), (12, 1, 11))
        self.assertIn(s["hanzi"]["char"], "火锅")
        self.assertEqual([(h["festival"], h["name"], h["n"]) for h in s["holidays"]], [("情人节", "小明", 6)])
        self.assertEqual(s["monthCompany"][1], {"name": "小明", "n": 12, "share": 100})
        self.assertIsNone(s["monthCompany"][7])  # 只有 1 条，不下结论

    def test_scope_selection(self):
        build(self.dir)
        msgs = load(self.dir)
        s = analyze(msgs, 2026, modules=["year", "rhythm"], months=(3, 5), groups_too=False)
        self.assertEqual(s["modules"], ["year", "rhythm"])
        self.assertTrue("2026-03" <= s["from"][:7] and s["to"][:7] <= "2026-05")
        self.assertEqual((s["recvGroup"], s["words"], s["portrait"], s["badges"]), (0, [], None, []))
        with self.assertRaises(ValueError):
            analyze(msgs, 2026, modules=[])

    def test_without_text_nothing_from_content_survives(self):
        build(self.dir, showcase=True)
        s = analyze(load(self.dir), 2026, read_text=False)
        self.assertEqual((s["words"], s["hanzi"], s["mbti"], s["topics"], s["moods"], s["chars"], s["textCount"]),
                         ([], None, None, None, None, 0, 0))
        self.assertFalse({"words", "mbti", "topics", "moods"} & set(s["modules"]))
        self.assertIsNone(s["unison"])
        self.assertGreater(s["sent"], 1000)   # 时间与次数不受影响
        self.assertGreater(s["recalls"], 0)
        self.assertNotIn("火锅", json.dumps(s, ensure_ascii=False))

    def test_mbti(self):
        social = {"opened": 90, "people": 9, "speak": 60, "focus": 30, "group": 40}
        quiet = {"opened": 30, "people": 1, "speak": 40, "focus": 90, "group": 0}
        warm = ["好喜欢这里，注意休息"] * 100
        cold = ["因为效率低，逻辑不通"] * 100
        talks = lambda mine, theirs: {f"c{i}": (mine, theirs) for i in range(5)}
        a, b = insights.mbti(talks(warm, cold), social), insights.mbti(talks(cold, warm), quiet)
        self.assertEqual((a["type"][0], a["type"][2]), ("E", "F"))
        self.assertEqual((b["type"][0], b["type"][2]), ("I", "T"))
        self.assertIsNone(insights.mbti({"c": (["嗯"] * 10, [])}, social))
        # 和对方说话方式一样，就在正中间
        same = insights.mbti(talks(warm + cold, warm + cold), social)
        self.assertEqual([v for _, _, v in same["axes"][1:]], [50, 50, 50])
        # 和同事只谈工作：那是场合，不影响性格
        work = {f"w{i}": (["因为项目数据有问题，效率太低"] * 200, ["好喜欢"] * 200) for i in range(5)}
        self.assertEqual(insights.mbti({**talks(warm, cold), **work}, social)["axes"], a["axes"])

    def test_happiest_is_laughter_not_politeness(self):
        chat = lambda fun, total=200: ["哈哈哈哈"] * fun + ["行"] * (total - fun)
        talks = {"老师": (["谢谢老师，太好了"] * 150 + ["收到"] * 50, ["好的，加油"] * 200),
                 "好友": (chat(50), chat(30)), "路人": (chat(8, 31), chat(0, 30))}
        found = insights.happiest(talks, lambda t: "开心" if "太好了" in t else None, str)
        self.assertEqual(found[0]["name"], "好友")
        self.assertLess(next((x["joy"] for x in found if x["name"] == "老师"), 0), found[0]["joy"] / 2)

    def test_broken_times_and_characters(self):
        good = int(datetime(2026, 3, 1, 10).timestamp())
        rows = [[ts, "你好\ud83d\x00"] for ts in (0, -5, 10**14, 2**63, int(datetime(1999, 1, 1).timestamp()), good, good + 60)]
        (self.dir / "a.json").write_text(json.dumps({"session": {"id": "x", "nickname": "\u202e小明\ud83d"}, "messages": [
            {"createTime": ts, "isSend": 1, "content": text, "type": "文本消息"} for ts, text in rows]}), encoding="utf-8")
        page, s = generate(self.dir, self.dir / "out", year=ALL_YEARS, log=lambda _: None)
        self.assertEqual((s["years"], s["sent"], s["people"][0]["name"], s["chars"]), ([2026], 2, "小明", 4))
        self.assertNotIn("\u202e", page.read_text(encoding="utf-8"))

    def test_length_ignores_links_and_emoji_codes(self):
        self.assertEqual([length(t) for t in ("看这个 https://a.cn/x?y=1", "哈哈[捂脸][捂脸]", "OK 好的")], [3, 2, 4])

    @unittest.skipUnless(find_spec("jieba"), "未安装 jieba")
    def test_month_word_is_not_one_chatty_evening(self):
        from weyear.words import learn
        day = lambda d, h=20, i=0: datetime(2026, 1 + d // 28, 1 + d % 28, h, i % 60)
        rows = [(Msg(f"c{d % 5}", "友", False, True, 0, "文字", "今天下班好晚"), day(d)) for d in range(300)]
        rows += [(Msg("c1", "友", False, True, 0, "文字", t), day(d)) for d in range(28 * 3, 28 * 3 + 12)
                 for t in [["黑神话好难", "通关黑神话了", "玩黑神话吗", "黑神话"][d % 4]]]
        rows += [(Msg("c2", "友", False, True, 0, "文字", "钥匙呢钥匙"), day(28 * 3, 21, i)) for i in range(40)]
        rows.sort(key=lambda r: r[1])
        texts = [m.text for m, _ in rows]
        self.assertIn("黑神话", learn(texts))                        # 词典里没有，从聊天里学到
        found = insights.slot_words(rows, ["钥匙", "黑神话", "下班"], lambda t: t.month - 1, 12)
        self.assertEqual([w for w, _ in found[3]], ["黑神话"])       # 一晚上刷屏的“钥匙”不算

    @unittest.skipUnless(find_spec("jieba"), "未安装 jieba")
    def test_words_are_real_words(self):
        self.assertEqual(tokens("周末一起去吃火锅吧，我刚下班有点累"), ("周末", "火锅", "下班"))
        self.assertEqual(tokens("这个 bug 我来看看[捂脸]"), ("bug",))

    def test_all_years(self):
        self._csv([(datetime(y, 3, 1, 9, i), i % 2, "想吃火锅") for y in (2023, 2025) for i in range(12)])
        msgs = load(self.dir)
        s = analyze(msgs, ALL_YEARS)
        self.assertEqual((s["years"], s["title"], s["slots"]), ([2023, 2024, 2025], "2023–2025", ["2023", "2024", "2025"]))
        self.assertEqual((s["sent"], s["months"]), (12, [[6, 6], [0, 0], [6, 6]]))
        self.assertEqual([x and x["n"] for x in s["monthCompany"]], [12, None, 12])
        self.assertEqual((len(s["ticks"]), sum(s["people"][0]["months"])), (12, 24))
        self.assertIsNone(s["compare"])
        page, _ = generate(self.dir, self.dir / "out", year=ALL_YEARS, log=lambda _: None)
        self.assertEqual(page.name, "WeYear_2023–2025.html")
        one = analyze([m for m in msgs if m.ts > datetime(2025, 1, 1).timestamp()], ALL_YEARS)
        self.assertEqual((one["title"], len(one["slots"])), ("2025", 12))   # 只有一年时与单年完全一样

    def test_pipeline_progress_and_export_folder(self):
        self._csv([(datetime(2026, 5, 1, 10, i), i % 2, "你好") for i in range(4)])
        seen = []
        page, _ = generate(self.dir, self.dir / "out", progress=lambda f, t: seen.append((f, t)), log=lambda _: None)
        self.assertTrue(page.exists())
        values = [f for f, _ in seen]
        self.assertEqual(values, sorted(values))
        self.assertEqual(seen[-1], (1, "完成"))
        with self.assertRaisesRegex(LoadError, "2019"):
            generate(self.dir, self.dir / "out", year=2019, log=lambda _: None)

    def test_json(self):
        (self.dir / "a.json").write_text(json.dumps({"session": {"id": "9", "nickname": "群", "type": "群聊"}, "messages": [
            {"createTime": 1767600000, "isSend": 1, "content": "hi", "type": "文本消息"},
            {"createTime": 1767600001000, "isSend": 0, "content": "yo", "type": "图片消息", "senderUsername": "b"}]}), encoding="utf-8")
        m = load(self.dir)
        self.assertEqual([(x.name, x.group, x.me, x.kind) for x in m], [("群", True, True, "文字"), ("群", True, False, "图片")])


if __name__ == "__main__":
    unittest.main()
