import ast
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from weyear.loader import LoadError, NeedMe, is_export, load
from weyear.source import find_source

ROOT = Path(__file__).resolve().parent.parent
at = lambda *a: int(datetime(2026, *a).timestamp())


class LoaderTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name).resolve()

    def write(self, name, content, encoding="utf-8"):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False), encoding=encoding)
        return path

    def brief(self, source=None, **kw):
        return [(m.name, m.group, m.me, m.ts, m.kind, m.text) for m in load(source or self.dir, **kw)]

    def test_template_is_readable(self):
        msgs = load(ROOT / "weyear" / "template.csv")
        self.assertEqual([(m.name, m.group, m.me, m.kind, m.secs) for m in msgs], [
            ("小明", False, False, "文字", 0), ("小明", False, True, "文字", 0), ("小明", False, False, "图片", 0),
            ("小明", False, True, "通话", 765), ("周末爬山小队", True, False, "文字", 0), ("周末爬山小队", True, True, "语音", 8)])

    def test_csv_in_many_shapes(self):
        want = [("小明", False, False, at(3, 1, 10, 2), "文字", "在吗"), ("小明", False, True, at(3, 1, 10, 3), "文字", "在，怎么了")]
        for i, (text, code) in enumerate([
                ("时间,本人,内容\n2026-03-01 10:02,否,在吗\n2026-03-01 10:03,是,\"在，怎么了\"\n", "utf-8-sig"),
                ("日期,发送者,消息内容\n2026/3/1 10:02,小明,在吗\n2026/3/1 10:03,我,\"在，怎么了\"\n", "gb18030"),   # 表格软件另存的编码
                (f"Create_Time;Is_Sender;StrContent;Type\n{at(3, 1, 10, 2)};0;在吗;1\n{at(3, 1, 10, 3)}000;1;在，怎么了;1\n", "utf-8"),
                ("timestamp\tfrom me\tmessage\n2026-03-01T10:02:00\tfalse\t在吗\n2026-03-01T10:03:00\ttrue\t在，怎么了\n", "utf-16")]):
            with self.subTest(i):
                folder = self.dir / str(i)
                path = self.write(f"{i}/小明.csv", text, code)
                self.assertTrue(is_export(path))
                self.assertEqual(self.brief(folder), want)

    def test_many_chats_in_one_file_stay_apart(self):
        row = "2026-03-01 10:0{},{},{},是,嗨\n"
        for i, head in enumerate(["会话ID,会话名称", "chat_id,备注", "群ID,昵称", "联系人,好友名称"]):
            with self.subTest(head):
                self.write(f"{i}.csv", f"时间,{head},本人,内容\n" + row.format(1, "a", "小明") + row.format(2, "b", "小明") + row.format(3, "c", "小红"))
                msgs = load(self.dir / f"{i}.csv")          # 两个好友同名，也不能混在一起
                self.assertEqual((len({m.chat for m in msgs}), [m.name for m in msgs]), (3, ["小明", "小明", "小红"]))
        for i, head in enumerate(["会话名称", "备注", "联系人", "群名"]):    # 只有名称，没有 ID
            self.write(f"n{i}.csv", f"时间,{head},本人,内容\n2026-03-01 10:01,小明,是,嗨\n2026-03-01 10:02,小红,是,嗨\n")
            self.assertEqual([m.chat for m in load(self.dir / f"n{i}.csv")], ["小明", "小红"], head)
        self.write("项目组.csv", "时间,发送者,昵称,本人,内容\n2026-03-01 10:01,x1,小明,否,嗨\n2026-03-01 10:02,x2,小红,否,嗨\n")
        self.assertEqual({m.name for m in load(self.dir / "项目组.csv")} & {"项目组"}, {"项目组"})   # 这里的昵称是发送者的

    def test_numeric_types_with_tagged_content(self):
        body = ['在吗', '<msg><img len="3"/></msg>', '<msg><voicemsg length="2"/></msg>', '<msg><emoji/></msg>', '<?xml version="1.0"?><msg><videomsg/></msg>',
                '<voipmsg><msg>通话时长 05:20</msg></voipmsg>', '<msg><appmsg><title>x</title></appmsg></msg>']
        self.write("小明.csv", "CreateTime,Type,IsSender,StrContent\n" + "".join(f"{at(3, 1, 10, i)},{i + 40},0,\"{b.replace(chr(34), chr(34) * 2)}\"\n" for i, b in enumerate(body)))
        self.assertEqual([(m.kind, m.secs) for m in load(self.dir)], [("文字", 0), ("图片", 0), ("语音", 0), ("表情包", 0), ("视频", 0), ("通话", 320), ("其他", 0)])

    def test_unnamed_group_does_not_show_its_id(self):
        self.write("a.csv", "时间,会话ID,群聊,本人,内容\n2026-03-01 10:01,12345678901@g.us,是,否,嗨\n")
        self.assertEqual(load(self.dir)[0].name, "未命名群聊·8901")

    def test_json_nested_anyhow(self):
        rows = [{"time": at(3, 1, 10), "fromMe": False, "text": "在吗"}, {"time": at(3, 1, 11), "fromMe": True, "text": "在"}]
        want = [("小明", False, False, at(3, 1, 10), "文字", "在吗"), ("小明", False, True, at(3, 1, 11), "文字", "在")]
        for i, data in enumerate([rows, {"messages": rows}, {"session": {"displayName": "小明"}, "data": rows},
                                  {"version": 1, "chats": [{"name": "小明", "id": 5, "messages": rows}]}]):
            with self.subTest(i):
                self.write(f"{i}/小明.json", data)
                self.assertEqual(self.brief(self.dir / str(i)), want)
        self.write("l/小明.jsonl", "\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
        self.assertEqual(self.brief(self.dir / "l"), want)

    def test_telegram_export(self):
        say = lambda who, uid, h, text, **more: {"id": h, "type": "message", "date": f"2026-03-01T{h}:00:00", "date_unixtime": str(at(3, 1, h)),
                                                 "from": who, "from_id": f"user{uid}", "text": text} | more
        chats = [{"name": "Mia", "type": "personal_chat", "id": 2, "messages": [
                    say("Mia", 2, 10, ["看", {"type": "link", "text": "a.com"}]), say("Leo", 1, 11, "", media_type="voice_message", duration_seconds=7),
                    say("Leo", 1, 12, "", photo="p.jpg"), {"id": 9, "type": "service", "date": "2026-03-01T13:00:00", "date_unixtime": str(at(3, 1, 13)),
                     "actor": "Mia", "actor_id": "user2", "action": "phone_call", "duration_seconds": 65, "text": ""}]},
                 {"name": "爬山", "type": "private_group", "id": 3, "messages": [say("Ann", 4, 14, "走"), say("Leo", 1, 15, "好")]},
                 {"name": "新闻", "type": "public_channel", "id": 6, "messages": [say("新闻", 6, 16, "头条")]},
                 {"type": "saved_messages", "id": 1, "messages": [say("Leo", 1, 17, "备忘")]}]
        path = self.write("full/result.json", {"personal_information": {"user_id": 1, "first_name": "Leo"}, "chats": {"about": "", "list": chats}})
        msgs = load(path)
        self.assertEqual([(m.name, m.group, m.me, m.kind, m.text, m.secs) for m in msgs], [
            ("Mia", False, False, "文字", "看a.com", 0), ("Mia", False, True, "语音", "", 7), ("Mia", False, True, "图片", "", 0),
            ("Mia", False, False, "通话", "", 65), ("爬山", True, False, "文字", "走", 0), ("爬山", True, True, "文字", "好", 0)])
        one = self.write("one/result.json", chats[0])      # 只导出一个私聊：里面没写谁是本人，但对方就是会话名
        self.assertEqual([m.me for m in load(one)][:3], [False, True, True])

    def test_whatsapp_export(self):
        for i, text in enumerate([
                "3/1/26, 10:02 AM - Messages are end-to-end encrypted.\n3/1/26, 10:02 AM - Mia: hi\nsecond line\n3/13/26, 1:05 PM - Leo: <Media omitted>\n",
                "[01/03/2026, 10:02:00] Mia: hi\nsecond line\n[13/03/2026, 13:05:00] Leo: \u200eimage omitted\n",
                "2026/3/1 上午10:02 - Mia: hi\nsecond line\n2026/3/13 下午1:05 - Leo: <省略多媒体文件>\n"]):
            with self.subTest(i):
                path = self.write(f"{i}/WhatsApp Chat with Mia.txt", text)
                self.assertTrue(is_export(path))
                msgs = [m for m in load(path) if m.kind != "系统"]
                self.assertEqual([(m.name, m.me, m.ts, m.text) for m in msgs],
                                 [("Mia", False, at(3, 1, 10, 2), "hi\nsecond line"), ("Mia", True, at(3, 13, 13, 5), "")])

    def test_transcript_with_name_line(self):
        path = self.write("小明.txt", "消息记录\n\n2026-03-01 10:02:00 小明(12345)\n在吗\n[图片]\n\n2026-03-01 10:03:00 阿岳<a@b.c>\n[图片]\n")
        self.assertEqual([(m.me, m.kind, m.text) for m in load(path)], [(False, "文字", "在吗\n[图片]"), (True, "图片", "")])

    def test_who_is_me(self):
        head = "会话,发送者,时间,内容\n"
        line = lambda chat, who, h: f"{chat},{who},2026-03-01 {h}:00,你好\n"
        self.write("a.csv", head + line("小明", "小明", 10) + line("小明", "阿岳", 11) + line("同学群", "小红", 12) + line("同学群", "阿岳", 13)
                   + line("同学群", "小刚", 14) + line("同学群", "小丽", 15))
        self.assertEqual([m.me for m in load(self.dir)], [False, True, False, True, False, False])   # 从私聊推出，用到群聊
        self.write("a.csv", head + "".join(line("同学群", n, 10 + i) for i, n in enumerate(["小红", "阿岳", "小刚"])))
        with self.assertRaises(NeedMe) as e:
            load(self.dir)
        self.assertEqual(sorted(e.exception.names), ["小刚", "小红", "阿岳"])
        self.assertEqual(sum(m.me for m in load(self.dir, me="阿岳")), 1)
        with self.assertRaisesRegex(LoadError, "没有找到“路人”"):
            load(self.dir, me="路人")

    def test_same_chat_in_two_formats_counts_once(self):
        rows = [{"时间": "2026-03-01 10:00", "发送者": n, "内容": "嗨"} for n in ("我", "小明")]
        self.write("导出/小明/chat.json", rows)
        self.write("导出/小明/chat.csv", "时间,发送者,内容\n2026-03-01 10:00,我,嗨\n2026-03-01 10:00,小明,嗨\n")
        self.write("导出/小明/chat.txt", "2026-03-01 10:00:00 我\n嗨\n2026-03-01 10:00:00 小明\n嗨\n")
        self.assertEqual(find_source(self.dir), self.dir / "导出")
        self.assertEqual([(m.name, m.me) for m in load(self.dir / "导出")], [("小明", True), ("小明", False)])

    def test_unrelated_files_are_ignored(self):
        self.write("账单.csv", "日期,金额\n2026-01-01,3\n")
        self.write("package.json", '{"name": "x", "message": 1}')
        self.write("说明.txt", "今天天气不错\n2026 年的计划\n")
        self.write("WeYear_2026.json", '{"time": 1, "content": 2}')
        self.assertIsNone(find_source(self.dir))
        with self.assertRaisesRegex(LoadError, "没有找到聊天记录"):
            load(self.dir)

    def test_long_files_are_recognized_wherever_the_sample_is_cut(self):
        for pad in range(6):       # 只读开头一段来判断，截断处可能落在半个汉字上
            path = self.write(f"{pad}.csv", "时间,内容" + "," * pad + "\n" + "2026-03-01 10:00,今天天气不错\n" * 2000, "utf-8-sig")
            self.assertTrue(is_export(path), pad)

    def test_only_reads_files(self):
        banned = {"socket", "requests", "urllib", "http", "ftplib", "smtplib", "websocket", "sqlite3", "subprocess"}
        for path in sorted((ROOT / "weyear").glob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
                self.assertFalse(banned & {n.split(".")[0] for n in names}, path.name)


if __name__ == "__main__":
    unittest.main()
