"""读取聊天记录，统一成 Msg。只读取文件，不修改，不联网。

支持 CSV、JSON、JSONL 和 TXT。列名、字段名和文件的组织方式不必完全一致，常见的写法都会尝试识别；
Telegram（JSON）和 WhatsApp（TXT）自带的导出文件可以直接使用。
"""
from __future__ import annotations

import csv
import io
import json
import re
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


class LoadError(Exception):
    """可以直接展示给使用者的错误。"""


class NeedMe(LoadError):
    """数据里没有写明哪些消息是本人发的，需要使用者从 names 里选出自己。"""

    def __init__(self, names: list[str]):
        super().__init__("没有认出哪一位是你，请用 --me 指定：" + "、".join(names))
        self.names = names


@dataclass(slots=True)
class Msg:
    chat: str       # 会话 ID
    name: str       # 会话显示名
    group: bool
    me: bool        # 是否本人发送
    ts: int         # 秒级时间戳
    kind: str       # 文字 / 图片 / 语音 ...
    text: str = ""
    secs: float = 0  # 语音或通话时长


@dataclass(slots=True)
class Row:
    """一条还没有确定“是不是本人”的消息。"""
    msg: Msg
    mine: bool | None
    sender: str
    sender_id: str


# ---------- 字段与类型 ----------

# 比较前会去掉大小写、空格、下划线、连字符，以及开头的 str
ALIASES = {
    "time": ("dateunixtime", "timestamp", "createtime", "time", "datetime", "date", "sendtime", "sentat", "createdat", "ts",
             "时间", "日期", "发送时间", "消息时间", "时间戳"),
    "text": ("content", "text", "message", "msg", "body", "内容", "消息内容", "消息", "文字"),
    "mine": ("issender", "issend", "isself", "isme", "fromself", "fromme", "isfromme", "outgoing", "isoutgoing", "mine",
             "本人", "是否本人", "是否自己发送", "是否发送", "是否是我", "我发的"),
    "sender": ("sendername", "senderdisplayname", "sender", "from", "author", "发送者", "发送人", "发言人"),
    "sender_id": ("fromid", "senderid", "senderusername", "authorid", "发送者id", "发送人id"),
    "chat": ("talkerid", "talker", "chatid", "chat", "conversationid", "conversation", "sessionid", "session", "room", "channel",
             "会话id", "对话id", "聊天id", "群id", "好友id", "会话", "对话", "聊天对象", "聊天", "联系人"),
    "name": ("chatname", "conversationname", "sessionname", "remark", "displayname", "nickname",
             "会话名称", "会话名", "对话名称", "聊天名称", "群名", "群名称", "好友", "好友名称", "备注", "昵称"),
    "kind": ("typename", "mediatype", "messagetype", "msgtype", "kind", "type", "消息类型", "类型"),
    "secs": ("durationseconds", "duration", "seconds", "时长", "秒数"),
    "group": ("isgroup", "group", "chattype", "群聊", "是否群聊"),
}
KINDS = [(re.compile(p, re.I), k) for p, k in (
    ("系统|system|service|notice|notification", "系统"), ("红包|red.?(packet|envelope)", "红包"), ("转账|transfer", "转账"),
    ("通话|电话|call|voip", "通话"), ("语音|voice|audio", "语音"), ("表情|贴纸|sticker|emoji|animation|gif", "表情包"),
    ("图片|图像|照片|image|photo|picture|img", "图片"), ("视频|video", "视频"), ("文件|文档|file|document", "文件"),
    ("位置|location", "位置"), ("名片|contact", "名片"), ("链接|link|url", "链接"), ("戳|拍了?.?拍|poke|nudge", "戳一戳"),
    ("文本|文字|引用|text|reply|quote|message|chat", "文字"))]
SELF = {"我", "本人", "自己", "me", "you", "myself"}
YES = {"1", "1.0", "true", "yes", "y", "是", "我", "out", "outgoing", "sent", "发送"}
NOT_CHATS = re.compile("saved_messages|bot_chat|channel")       # 收藏夹、机器人和频道不是聊天
GROUP = re.compile("group|群|room", re.I)
RECALL = re.compile(r"撤回了?一条消息|^(you deleted this message|this message was deleted|you unsent)", re.I)
OMITTED = re.compile(r"omitted|已忽略|已省略|省略", re.I)
GENERIC = {"chat", "chats", "message", "messages", "result", "export", "聊天记录", "消息记录"}   # 说明不了是和谁聊的文件名


def _key(name) -> str:
    return re.sub(r"[\s_\-]", "", str(name)).lower().removeprefix("str")


# 这几个说的一定是会话；而“昵称、备注”在有发送者一列时，可能说的是发送者
CHAT_NAMES = ("chatname", "conversationname", "sessionname", "会话名称", "会话名", "对话名称", "聊天名称", "群名", "群名称", "好友", "好友名称")
LOOKUP = {field: {a: i for i, a in enumerate(names)} for field, names in ALIASES.items()}


def _pick(record: dict) -> dict:
    norm = {_key(k): v for k, v in record.items() if v not in (None, "")}
    return {field: next((norm[a] for a in names if a in norm), None) for field, names in ALIASES.items()}


def _parse_time(v) -> int:
    s = str(v).strip()
    if re.fullmatch(r"\d{9,}(\.\d+)?", s):
        n = float(s)
        while n > 1e11:      # 毫秒、微秒
            n /= 1000
        return int(n)
    s = re.sub(r"[年月/.](?=\d)", "-", s.split("+")[0]) if re.match(r"\d{4}[年/.]", s) else s
    s = s.replace("日", " ").replace("Z", "+00:00").strip()
    try:
        return int(datetime.fromisoformat(s).timestamp())
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return int(datetime.strptime(s, fmt).timestamp())
            except ValueError:
                pass
    raise ValueError(s)


def _seconds(v) -> float:
    """12.5、“3:05”、“通话时长 01:02:03”都换算成秒。"""
    s = str(v or "")
    if m := re.search(r"(?:(\d+):)?(\d+):(\d+)", s):
        return int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3])
    m = re.search(r"\d+(\.\d+)?", s)
    return float(m[0]) if m else 0


def _plain(v) -> str:
    """文字可能是分段的列表（加粗、链接各成一段），拼回一句。"""
    if isinstance(v, list):
        return "".join(p if isinstance(p, str) else str(p.get("text", "")) if isinstance(p, dict) else "" for p in v)
    if isinstance(v, dict):
        return _plain(v.get("text") or v.get("content") or "")
    return str(v or "")


def _kind(raw, text: str) -> str:
    """类型列优先；没有类型列，或写的是数字代号时，从内容判断。"""
    raw = str(raw or "").strip()
    if RECALL.search(text) and len(text) < 60:
        return "系统"
    if raw and not raw.replace(".", "").isdigit():
        return next((k for rx, k in KINDS if rx.search(raw)), "其他")
    short = text.strip()
    if short.startswith("<") and (tags := re.findall(r"<(?!/|\?)(\w+)", short[:4000])):    # 内容是一段标签时，看标签名
        words = " ".join(tags)
        return next((k for rx, k in KINDS[1:-1] if rx.search(words)), "其他")
    if len(short) <= 24 and (re.fullmatch(r"\[[^\[\]]+\]", short) or OMITTED.search(short)):
        found = next((k for rx, k in KINDS[1:-1] if rx.search(short)), None)
        if found:
            return found
        if OMITTED.search(short):
            return "其他"
    return "其他" if not short or short.startswith(("<?xml", "<msg")) else "文字"


# ---------- 各种文件 ----------

def _read_text(path: Path) -> str:
    data = path.read_bytes()
    codes = ("utf-16",) if data[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "gb18030")
    for code in codes:
        try:
            return data.decode(code)
        except UnicodeDecodeError:
            pass
    raise LoadError(f"{path.name} 的文字编码无法识别，请另存为 UTF-8。")


def _title(path: Path) -> str:
    """从文件名看出是和谁聊的；文件名没有意义时用文件夹名。"""
    name = path.parent.name if path.stem.lower().strip("_") in GENERIC else path.stem
    for rx in (r"^WhatsApp Chat (?:with|-) (.+)$", r"^与\s*(.+?)\s*的\s*WhatsApp.*$", r"^WhatsApp 聊天\s*-?\s*(.+)$"):
        if m := re.match(rx, name, re.I):
            return m[1]
    return name


def _table(text: str) -> list[dict]:
    csv.field_size_limit(2**31 - 1)
    head = text.split("\n", 1)[0]
    mark = max(",\t;", key=head.count)
    return list(csv.DictReader(io.StringIO(text, newline=""), delimiter=mark))


def _is_messages(value) -> bool:
    if not isinstance(value, list):
        return False
    for item in value[:20]:
        if isinstance(item, dict):
            keys = {_key(k) for k in item}
            if keys & LOOKUP["time"].keys() and keys & LOOKUP["text"].keys():
                return True
    return False


def _blocks(data, about: dict, depth: int = 0):
    """在任意层级里找出消息列表，连同它所属会话的说明一起返回。"""
    if _is_messages(data):
        yield data, about
    elif depth < 6 and isinstance(data, list):
        for item in data:
            yield from _blocks(item, {}, depth + 1)
    elif depth < 6 and isinstance(data, dict):
        info = {k: v for k, v in data.items() if not isinstance(v, (list, dict))}
        for k, v in data.items():       # 会话说明有时单独放在 session、chat 这样的小节里
            if isinstance(v, dict) and _key(k) in ("session", "chat", "conversation", "info", "contact", "meta"):
                info |= {a: b for a, b in v.items() if not isinstance(b, (list, dict))}
        for v in data.values():
            if isinstance(v, (list, dict)):
                yield from _blocks(v, info, depth + 1)


HEAD = re.compile(
    r"^\[?(?P<date>\d{1,4}[/.\-年]\s?\d{1,2}[/.\-月]\s?\d{1,4}日?),?\s+(?P<before>[上下]午|凌晨|早上|中午|晚上|[AP]M)?\s?"
    r"(?P<time>\d{1,2}:\d{2}(?::\d{2})?)\s?(?P<after>[AaPp]\.?\s?[Mm]\.?)?\]?\s*(?:[-–]\s)?(?P<rest>.*)$")
INVISIBLE = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")


def _lines(text: str) -> list[str]:
    return INVISIBLE.sub("", text).replace("\u202f", " ").replace("\xa0", " ").splitlines()


def _transcript(text: str) -> list[dict]:
    """逐行的文字记录。两种写法都可以：

    2026/3/1 10:02 - 小明: 在吗              2026-03-01 10:02:33 小明
    [2026/3/1, 10:02:33] 小明: 在吗          在吗
    """
    entries: list[tuple[re.Match, list[str]]] = []
    for line in _lines(text):
        if m := HEAD.match(line):
            entries.append((m, []))
        elif entries:
            entries[-1][1].append(line)
    if not entries:
        return []
    speech = re.compile(r"^(.{1,60}?)[:：]\s?(.*)$")
    inline = sum(bool(speech.match(m["rest"])) for m, _ in entries) * 2 >= len(entries)
    dates = [[int(x) for x in re.findall(r"\d+", m["date"])] for m, _ in entries]

    def stamp(order: tuple[int, int, int]) -> list[int | None]:
        out = []
        for (m, _), d in zip(entries, dates):
            hour, *rest = (int(x) for x in m["time"].split(":"))
            mark = (m["before"] or m["after"] or "").replace(".", "").replace(" ", "").lower()
            if mark in ("pm", "下午", "晚上", "中午") and hour < 12 and not (mark == "中午" and hour == 11):
                hour += 12
            elif mark in ("am", "凌晨", "上午") and hour == 12:
                hour = 0
            year = d[order[0]] + (2000 if d[order[0]] < 100 else 0)
            try:
                out.append(int(datetime(year, d[order[1]], d[order[2]], hour, *rest).timestamp()))
            except ValueError:
                out.append(None)
        return out
    # 年月日的先后各地不同：选能全部解析、并且时间依次递增的那一种
    orders = [(0, 1, 2)] if any(d[0] > 31 for d in dates) else [(2, 1, 0), (2, 0, 1), (0, 1, 2)]
    times = min((stamp(o) for o in orders),
                key=lambda ts: (sum(t is None for t in ts), sum(b < a for a, b in zip(ts, ts[1:]) if a and b)))
    rows = []
    for (m, more), ts in zip(entries, times):
        if ts is None:
            continue
        if inline:
            said = speech.match(m["rest"])
            sender, words = (said[1], [said[2], *more]) if said else ("", [m["rest"], *more])
        else:
            sender, words = re.sub(r"\s*[(<（][^()<>（）]*[)>）]\s*$", "", m["rest"]), more
        row = {"time": ts, "sender": sender.strip(), "text": "\n".join(words).strip()}
        rows.append(row if sender else row | {"type": "system"})
    return rows


def _load(path: Path) -> list[Row]:
    text = _read_text(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return _rows(_table(text), path, {})
    if suffix == ".txt":
        return _rows(_transcript(text), path, {})
    try:
        data = [json.loads(line) for line in text.splitlines() if line.strip()] if suffix == ".jsonl" else json.loads(text)
    except json.JSONDecodeError as e:
        raise LoadError(f"{path.name} 不是有效的 JSON：{e}") from e
    owner = data.get("personal_information") if isinstance(data, dict) else None
    mine = f"user{owner['user_id']}" if isinstance(owner, dict) and "user_id" in owner else None
    return [r for records, about in _blocks(data, {}) for r in _rows(records, path, about, mine)]


def _rows(records: list, path: Path, about: dict, owner: str | None = None) -> list[Row]:
    """about 是会话的说明（JSON 文件才有）；owner 是文件里写明的本人 ID。"""
    if not records or NOT_CHATS.search(str(about.get("type", ""))):
        return []
    title = _title(path)
    info = _pick(about)
    chat0 = str(about.get("id") or info["chat"] or info["name"] or about.get("name") or title)
    name0 = str(info["name"] or about.get("name") or info["chat"] or title)
    columns = {_key(k) for rec in records[:50] if isinstance(rec, dict) for k in rec}
    by_name = bool(columns & set(CHAT_NAMES)) or not columns & LOOKUP["sender"].keys()   # 没有会话 ID 时，能否用名称区分会话
    out, bad = [], 0
    for rec in records:
        r = _pick(rec) if isinstance(rec, dict) else None
        try:
            ts = _parse_time(r["time"])
        except (ValueError, OverflowError, TypeError):
            bad += 1
            continue
        text = _plain(r["text"])
        label = r["kind"]
        if str(label or "message").lower() == "message":      # 只说明“是一条消息”，具体看附带了什么
            label = "图片" if rec.get("photo") else "文件" if rec.get("file") else label
        kind = _kind(label, text)
        if rec.get("action") == "phone_call":
            kind = "通话"
        sender, sender_id = str(r["sender"] or ""), str(r["sender_id"] or r["sender"] or "")
        mine = None
        if r["mine"] is not None:
            mine = str(r["mine"]).strip().lower() in YES
        elif owner:
            mine = sender_id == owner
        elif sender.strip().lower() in SELF:
            mine = True
        if text.startswith("你撤回了"):
            mine = True
        secs = 0.
        if kind in ("语音", "通话"):       # 没有时长列时，只认内容里“12:45”这样的写法
            secs = _seconds(r["secs"]) if r["secs"] else _seconds(m[0]) if (m := re.search(r"(\d+:)?\d+:\d+", text)) else 0
        # 文件带有会话说明时，每条里的“昵称”往往是发送者，不能当成会话名
        named = r["name"] if by_name else None
        chat = chat0 if about else str(r["chat"] or named or title)
        name = name0 if about else str(named or (r["name"] if r["chat"] else None) or r["chat"] or title)
        flag = str(r["group"] if r["group"] is not None else about.get("type") or info["group"] or "").strip().lower()
        group = flag in YES or bool(GROUP.search(flag)) or bool(re.search(r"@(\w*room|g\.us)$", chat))
        out.append(Row(Msg(chat, name, group, False, ts, kind, text if kind in ("文字", "系统") else "", secs), mine, sender, sender_id))
    if any(r.sender.strip().lower() in SELF for r in out):    # 已经有人写作“我”，其余的就都是别人
        for r in out:
            r.mine = bool(r.mine)
    if not out and bad:
        raise LoadError(f"{path.name} 里没有识别出有效的时间。")
    if bad:
        print(f"  提示：{path.name} 有 {bad} 条无法识别，已跳过")
    _name_chats(out, title, bool(about))
    return out


def _name_chats(rows: list[Row], title: str, named: bool) -> None:
    """补全群聊标记，并让同一个会话只用一个显示名。"""
    chats: dict[str, list[Row]] = {}
    for r in rows:
        chats.setdefault(r.msg.chat, []).append(r)
    for chat, items in chats.items():
        people = {r.sender for r in items if r.sender and r.msg.kind != "系统" and r.sender.strip().lower() not in SELF}
        if any(r.msg.group for r in items) or len(people) > 2:
            # 群里的昵称是发送者的，会话名改用文件名或会话列
            names = {r.msg.name for r in items}
            name = items[0].msg.name if named or len(names) == 1 else title if len(chats) == 1 else chat
            if m := re.fullmatch(r"\w*?(\w{1,4})@[\w.]+", name):    # 只有一串 ID，没有群名
                name = f"未命名群聊·{m[1]}"
            for r in items:
                r.msg.group, r.msg.name = True, name
        else:  # 有的工具会在本人的消息里写本人昵称，所以优先取对方消息里的
            votes = Counter()
            for r in items:
                votes[r.msg.name] += 1 if r.mine else 1000
            for r in items:
                r.msg.name = votes.most_common(1)[0][0]


# ---------- 找出本人 ----------

def _who(rows: list[Row], me: str | None) -> None:
    unknown = [r for r in rows if r.mine is None and r.sender]
    if unknown and not me:
        me = _guess(unknown)
        if me is None:
            count = Counter(r.sender for r in unknown if r.msg.kind != "系统")
            raise NeedMe([n for n, _ in count.most_common(12)])
    if me and unknown and not any(me in (r.sender, r.sender_id) for r in unknown):
        raise LoadError(f"聊天记录里没有找到“{me}”发送的消息。")
    for r in rows:
        r.msg.me = r.mine if r.mine is not None else bool(me) and me in (r.sender, r.sender_id)


def _guess(rows: list[Row]) -> str | None:
    """私聊里除了对方就是本人。每个私聊投一票，结果明确时才采用。"""
    chats: dict[str, dict] = {}
    for r in rows:
        if not r.msg.group:
            chats.setdefault(r.msg.chat, {})[r.sender] = r.msg.name
    votes, seen = Counter(), Counter()
    for chat, people in chats.items():
        seen.update(people)
        rest = [p for p, name in people.items() if p not in (name, chat)]
        if len(rest) == 1 and len(people) == 2:
            votes[rest[0]] += 1
    if votes:
        (top, n), *others = votes.most_common(2)
        return top if n > sum(c for _, c in others) else None
    # 名字都对不上时：只有本人会出现在每一个私聊里
    everywhere = [p for p, n in seen.items() if n == len(chats)]
    return everywhere[0] if len(chats) > 1 and len(everywhere) == 1 else None


# ---------- 入口 ----------

SUFFIXES = (".csv", ".json", ".jsonl", ".txt")


def is_export(path: Path) -> bool:
    """看文件开头，判断是不是聊天记录：至少要有时间和内容。"""
    suffix = path.suffix.lower()
    if suffix not in SUFFIXES or path.name.startswith("WeYear_"):
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(16384)
    except OSError:
        return False
    if head[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = head[:len(head) // 2 * 2].decode("utf-16", "ignore")
    else:
        try:
            text = head.decode("utf-8-sig")
        except UnicodeDecodeError as e:   # 末尾截断半个字不算，其余按中文编码再试
            text = head.decode("utf-8-sig", "ignore") if e.start > len(head) - 8 else head.decode("gb18030", "ignore")
    if suffix == ".txt":
        return sum(bool(HEAD.match(line)) for line in _lines(text)[:80]) >= 2
    if suffix == ".csv":
        first = text.split("\n", 1)[0]
        keys = next(csv.reader([first], delimiter=max(",\t;", key=first.count)), [])
    else:
        keys = re.findall(r'"([^"\\]{1,30})"\s*:', text)
    names = {_key(k) for k in keys}
    return bool(names & LOOKUP["time"].keys()) and bool(names & LOOKUP["text"].keys())


EARLIEST = int(datetime(2000, 1, 1).timestamp())
BIDI = "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"


def tidy(msgs: list[Msg]) -> list[Msg]:
    """剔除时间明显有误的消息，并去掉无法保存的残缺字符。"""
    latest, out = time.time() + 86400, []
    for m in msgs:
        if EARLIEST <= m.ts <= latest:
            m.name = _printable(m.name) or "未命名"
            m.text = _printable(m.text) if m.text else ""
            out.append(m)
    out.sort(key=lambda m: m.ts)
    return out


def _printable(s: str) -> str:
    """去掉半个表情、控制字符和会打乱排版的方向符。"""
    if s.isprintable():
        return s
    return "".join(c for c in s if c in "\n\t" or not ("\ud800" <= c <= "\udfff" or c < " " or c in BIDI)).strip()


def load(source: Path, me: str | None = None, progress=None) -> list[Msg]:
    if not source.exists():
        raise LoadError(f"找不到：{source}")
    if source.is_file():
        if source.suffix.lower() not in SUFFIXES:
            raise LoadError("支持的文件类型：CSV、JSON、JSONL 和 TXT。")
        files = [source]
    else:
        found = sorted(p for p in source.rglob("*") if is_export(p))
        # 同一份聊天导出了几种格式时只读一种，避免重复计数
        best = {}
        for p in found:
            key = p.with_suffix("")
            if key not in best or RANK[p.suffix.lower()] < RANK[best[key].suffix.lower()]:
                best[key] = p
        files = sorted(best.values())
    if not files:
        raise LoadError("这里没有找到聊天记录。支持 CSV、JSON、JSONL 和 TXT，至少要有时间和内容。")
    rows: list[Row] = []
    for i, f in enumerate(files):
        if progress:
            progress(i / len(files) * .95)
        rows += _load(f)
    if not rows:
        raise LoadError("没有读取到任何聊天消息。")
    _who(rows, me)
    msgs = tidy([r.msg for r in rows])
    if not msgs:
        raise LoadError("聊天记录的时间都不正确，无法统计。")
    return msgs


RANK = {".json": 0, ".jsonl": 1, ".csv": 2, ".txt": 3}
