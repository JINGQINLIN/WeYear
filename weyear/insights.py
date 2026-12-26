"""进阶洞察：把一年的消息拆成画像、节律、关系、对话、语言等角度。

约定：
  * 每个函数只做一件事，返回可直接写进 JSON 的数字 / 名称，不返回任何消息原文；
  * 会话名一律经过 label(chat) 取得，隐藏方式由调用方决定；
  * 样本太小时返回 None 或空列表，由页面隐藏对应组件，不硬凑结论。
"""
from __future__ import annotations

import math
import re
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from statistics import median, quantiles

from .loader import Msg
from .words import bag, clean_text, length, weight

Row = tuple[Msg, datetime]
Label = Callable[[str], str]

SESSION_GAP = 30 * 60        # 私聊静默超过 30 分钟，算下一场对话
DAY_START = 5                # 一天从清晨 5 点算起，凌晨的消息归前一晚
REPLY_EDGES = [60, 300, 1800, 7200]          # 回复用时分档（秒）
SESSION_EDGES = [5, 20, 50, 100]             # 单场对话消息数分档
SURE = 10.83                 # 对数似然检验的门槛，对应千分之一的巧合概率
REUNION_DAYS = 60            # 中断这么多天后又聊起来，算久别重逢
LAUGH = re.compile(r"哈{2,}|hhh+|233+", re.I)
# 客套话：礼貌不等于开心，也不代表性格
FORMAL = re.compile("您|老师|收到|麻烦|请问|打扰|感谢|不好意思|谢谢(?!你)|辛苦了")
PHRASES = [
    ("谢谢", re.compile(r"谢谢|感谢|多谢|谢啦|谢了")),
    ("晚安", re.compile(r"晚安")),
    ("早安", re.compile(r"早安|早上好|^早[呀啊!！。~～]*$")),
    ("抱歉", re.compile(r"抱歉|对不起|不好意思")),
    ("辛苦了", re.compile(r"辛苦")),
    ("加油", re.compile(r"加油")),
    ("恭喜", re.compile(r"恭喜")),
    ("生日快乐", re.compile(r"生日快乐|生快")),
    ("好累", re.compile(r"好累|累死|太累|累了")),
    ("想你 / 爱你", re.compile(r"爱你|想你了|好想你")),
]


def _pct(a: float, b: float) -> int:
    return round(a / b * 100) if b else 0


def bins(values: Iterable[float], edges: list[int], *, inclusive: bool) -> list[int]:
    """inclusive=True 时每档包含上界（1–5 条），否则不含（<1 分钟）。"""
    out = [0] * (len(edges) + 1)
    find = bisect_left if inclusive else bisect_right
    for v in values:
        out[find(edges, v)] += 1
    return out


def by_chat(rows: list[Row]) -> dict[str, list[Row]]:
    chats: dict[str, list[Row]] = defaultdict(list)
    for m, t in rows:
        chats[m.chat].append((m, t))
    return chats


# ---------- 对话 ----------

def reply_gaps(private: dict[str, list[Row]], limit: int) -> tuple[list, list]:
    """返回（我的回复，对方的回复），元素为 (用时秒, 收到上一条的小时)。"""
    mine, theirs = [], []
    for items in private.values():
        for (a, ta), (b, _) in zip(items, items[1:]):
            if a.me != b.me and b.ts - a.ts <= limit:
                (mine if b.me else theirs).append((b.ts - a.ts, ta.hour))
    return mine, theirs


def replies(private: dict[str, list[Row]], limit: int) -> dict | None:
    mine, theirs = reply_gaps(private, limit)
    if not mine or not theirs:
        return None
    hours = defaultdict(list)
    for gap, h in mine:
        hours[h].append(gap)
    return {
        "mine": bins((g for g, _ in mine), REPLY_EDGES, inclusive=False),
        "theirs": bins((g for g, _ in theirs), REPLY_EDGES, inclusive=False),
        "myMedian": round(median(g for g, _ in mine)),
        "theirMedian": round(median(g for g, _ in theirs)),
        "byHour": [round(median(hours[h])) if len(hours[h]) >= 5 else None for h in range(24)],
    }


def sessions(private: dict[str, list[Row]], label: Label) -> dict | None:
    found = []  # (chat, 开始, 结束, 条数, 我开场, 我收尾)
    for chat, items in private.items():
        start = 0
        for i in range(1, len(items) + 1):
            if i == len(items) or items[i][0].ts - items[i - 1][0].ts > SESSION_GAP:
                a, b = items[start], items[i - 1]
                found.append((chat, a[1], b[1], i - start, a[0].me, b[0].me))
                start = i
    talks = [s for s in found if s[3] >= 2]
    if not talks:
        return None

    def card(s):
        return {"name": label(s[0]), "start": s[1].isoformat(timespec="minutes"),
                "secs": round((s[2] - s[1]).total_seconds()), "n": s[3]}
    return {
        "count": len(talks), "single": sum(s[3] == 1 and s[4] for s in found),
        "median": round(median(s[3] for s in talks)),
        "sizes": bins((s[3] for s in talks), SESSION_EDGES, inclusive=True),
        "myOpen": _pct(sum(s[4] for s in talks), len(talks)),
        "myClose": _pct(sum(s[5] for s in talks), len(talks)),
        "longest": card(max(talks, key=lambda s: s[2] - s[1])),
        "densest": card(max(talks, key=lambda s: s[3])),
    }


def calls(private: dict[str, list[Row]], label: Label) -> dict | None:
    people, best = [], None
    for chat, items in private.items():
        done = [(m.secs, t) for m, t in items if m.kind == "通话" and m.secs > 0]
        if not done:
            continue
        people.append({"name": label(chat), "secs": round(sum(s for s, _ in done)), "n": len(done)})
        top = max(done, key=lambda x: x[0])
        if best is None or top[0] > best[0]:
            best = (*top, chat)
    if not best:
        return None
    people.sort(key=lambda p: -p["secs"])
    return {"people": people[:6],
            "longest": {"name": label(best[2]), "secs": round(best[0]), "day": best[1].date().isoformat()}}


# ---------- 节律 ----------

def day_spans(sent: list[Row]) -> dict | None:
    """每天第一次开口和最后一次收声，单位为 5:00 起的分钟数。"""
    days: dict[date, list[int]] = {}
    for _, t in sent:
        s = t - timedelta(hours=DAY_START)
        minute = s.hour * 60 + s.minute
        cur = days.setdefault(s.date(), [minute, minute])
        cur[0], cur[1] = min(cur[0], minute), max(cur[1], minute)
    full = [v for v in days.values() if v[1] > v[0]]
    if len(full) < 14:
        return None
    first, last = [v[0] for v in full], [v[1] for v in full]
    qf, ql = quantiles(first, n=4), quantiles(last, n=4)
    return {"days": [[d.isoformat(), *v] for d, v in sorted(days.items())],
            "first": round(qf[1]), "last": round(ql[1]),
            "firstMid": [round(qf[0]), round(qf[2])], "lastMid": [round(ql[0]), round(ql[2])]}


def surges(sent: list[Row], label: Label, top: int = 3) -> list[dict]:
    """与前后各 14 天的中位数相比，突然变多的日子，以及那天主要在和谁说。"""
    if not sent:
        return []
    daily = Counter(t.date() for _, t in sent)
    lo, hi = min(daily), max(daily)
    scored = []
    for d, n in daily.items():
        around = [daily.get(x, 0) for k in range(-14, 15) if k and lo <= (x := d + timedelta(k)) <= hi]
        if len(around) < 14:
            continue
        base = median(around)
        if n >= 20 and n >= 2 * max(base, 1):
            scored.append((n - base, d, n, base))
    out = []
    for _, d, n, base in sorted(scored, reverse=True)[:top]:
        chat, k = Counter(m.chat for m, t in sent if t.date() == d).most_common(1)[0]
        out.append({"day": d.isoformat(), "n": n, "base": round(base), "name": label(chat), "share": _pct(k, n)})
    return sorted(out, key=lambda x: x["day"])


# ---------- 关系 ----------

def circles(private: dict[str, list[Row]]) -> dict | None:
    """互相说过话的人里，注意力有多集中，以及按聊天天数分成的四层。"""
    stats = []
    for items in private.values():
        mine = sum(m.me for m, _ in items)
        if 0 < mine < len(items):
            stats.append((len(items), len({t.date() for _, t in items})))
    if not stats:
        return None
    stats.sort(reverse=True)
    total = sum(n for n, _ in stats)
    entropy = -sum(n / total * math.log(n / total) for n, _ in stats)
    layers = []
    for lo, hi in ((100, 10**9), (30, 100), (7, 30), (0, 7)):
        inside = [n for n, d in stats if lo <= d < hi]
        layers.append({"people": len(inside), "share": round(sum(inside) / total * 100, 1)})
    return {"mutual": len(stats), "effective": round(math.exp(entropy), 1), "layers": layers,
            "top": [[k, _pct(sum(n for n, _ in stats[:k]), total)] for k in (1, 3, 5, 10, 20) if k <= len(stats)]}


def arrivals(every: dict[str, list[Row]], years: list[int], last_day: date, label: Label) -> dict:
    """新出现、久别重逢与渐渐安静的人。every 为全部年份的私聊。"""
    begin = min((items[0][1].date() for items in every.values()), default=date(years[0], 1, 1))
    fresh, back, quiet = [], [], []
    for chat, items in every.items():
        now = [(m, t) for m, t in items if t.year in years]
        if not now or not any(m.me for m, _ in now) or all(m.me for m, _ in now):
            continue
        first = items[0][1].date()
        # 记录开头 30 天内出现的人，很可能早就认识
        if first.year in years and (first - begin).days > 30 and len(now) >= 10:
            fresh.append({"name": label(chat), "day": first.isoformat(), "n": len(now)})
        returns = []
        for i, ((_, before), (_, when)) in enumerate(zip(items, items[1:]), 1):
            days = (when.date() - before.date()).days
            if when.year in years and days >= REUNION_DAYS:
                after = sum(t.date() <= when.date() + timedelta(30) for _, t in items[i:])
                if after >= 10:
                    returns.append((days, when, after))
        if returns:
            days, when, after = max(returns)
            back.append({"name": label(chat), "days": days, "day": when.date().isoformat(), "n": after})
        silent = (last_day - now[-1][1].date()).days
        if len(now) >= 50 and silent >= REUNION_DAYS:
            quiet.append({"name": label(chat), "days": silent, "day": now[-1][1].date().isoformat(), "n": len(now)})
    return {"freshCount": len(fresh), "since": begin.isoformat(),
            "fresh": sorted(fresh, key=lambda x: -x["n"])[:4],
            "back": sorted(back, key=lambda x: -x["days"])[:4],
            "quiet": sorted(quiet, key=lambda x: -x["n"])[:4]}


# ---------- 语言 ----------

def phrases(texts: list[Row], label: Label) -> list[dict]:
    out = []
    for name, rx in PHRASES:
        hits = [m for m, _ in texts if rx.search(m.text)]
        if not hits:
            continue
        to = Counter(m.chat for m in hits if not m.group).most_common(1)
        out.append({"name": name, "n": len(hits),
                    "to": label(to[0][0]) if to else None, "toN": to[0][1] if to else 0})
    return sorted(out, key=lambda x: -x["n"])


def joyful(text: str, mood: str | None) -> bool:
    """这句话是真的在开心：笑了，或者情绪是开心；客套话不算。"""
    if LAUGH.search(text):
        return True
    return mood == "开心" and not FORMAL.search(text)


def happiest(talks: dict[str, tuple[list[str], list[str]]], mood: Callable[[str], str | None], label: Label,
             least: int = 30) -> list[dict]:
    """和谁讲话最开心：两个人各有多少句是开心的，我占六成，对方占四成。

    话少的好友一两句玩笑就会冲得很高，所以每个人都先掺入 60 句“平均水平”的话。"""
    hits = {c: [[joyful(t, mood(t)) for t in side] for side in v] for c, v in talks.items() if len(v[0]) >= least}
    if not hits:
        return []
    usual = [sum(sum(h[i]) for h in hits.values()) / max(1, sum(len(h[i]) for h in hits.values())) for i in (0, 1)]
    rate = lambda h, i: (sum(h[i]) + 60 * usual[i]) / (len(h[i]) + 60)
    out = [{"name": label(c), "joy": round((rate(h, 0) * .6 + rate(h, 1) * .4) * 100, 1)} for c, h in hits.items()]
    return sorted((x for x in out if x["joy"] >= 1), key=lambda x: -x["joy"])[:8]


def slot_words(texts: list[Row], vocab: list[str], slot: Callable[[datetime], int], size: int) -> list[list]:
    """每个时段（月份 / 年份）的代表词。

    数的是“有多少个日子、多少个会话提到过”，而不是说了多少遍：某天晚上和一个人反复说的词，不能代表一个月。"""
    seen: list[dict] = [defaultdict(set) for _ in range(size)]
    for m, t in texts:
        seen[slot(t)][(t.date(), m.chat)].update(bag(m.text))
    return distinctive([list(d.values()) for d in seen], vocab, once=True)


# ---------- 聊天 MBTI ----------

# 娱乐性质：根据用词与聊天习惯推测，不是心理测评
MBTI_NAMES = {
    "INTJ": "深夜策划人", "INTP": "脑洞收藏家", "ENTJ": "群聊指挥官", "ENTP": "抬杠艺术家",
    "INFJ": "树洞守护者", "INFP": "已读诗人", "ENFJ": "气氛组组长", "ENFP": "快乐发射器",
    "ISTJ": "准点回复机", "ISFJ": "温柔备忘录", "ESTJ": "日程推进器", "ESFJ": "人间暖炉",
    "ISTP": "一字千金", "ISFP": "表情包画家", "ESTP": "说走就走派", "ESFP": "热闹本身",
}
# 每一极的说话特征，取自语言风格研究里常用的词类：抽象 / 具体、情感与关怀 / 因果与评判、筹划 / 随性
CUES = {
    "N": "觉得|感觉|可能|也许|好像|如果|万一|其实|为什么|意义|未来|以后|想象|比如|某种|本质|理解|想法|说不定",
    "S": r"\d|[一二三四五六七八九十两几]点|块钱|公里|斤|门口|楼|左|右|地址|快递|多少|哪里|位置",
    "F": "喜欢|开心|难过|感动|心疼|害怕|担心|想你|舍不得|委屈|难受|幸福|讨厌|温暖|可爱|羡慕|注意|早点睡|照顾|小心|没事吧|别太|抱抱|加油|谢谢你",
    "T": "因为|所以|因此|导致|既然|本质|前提|逻辑|理论上|合理|不合理|没必要|显然|原因|效率|对比|客观|优缺点|结论",
    "J": r"计划|安排|提前|准备好|排好|规划|打算|先.{0,6}再|下周|订好|约好|定下来|定好|记得|按时|之前要|清单|列个|一定要",
    "P": "随便|再说吧|到时候再|到时候看|看情况|都行|突然|临时|无所谓|没想好|随缘|走一步看一步|说走就走|改天|想到哪|懒得",
}
CUE_RX = {k: re.compile(v, re.I) for k, v in CUES.items()}
WORKING = re.compile("方案|项目|客户|会议|开会|论文|作业|考试|代码|数据|报告|实验|课程|文件")
# 一般人每句话里出现的比例，只在没有对方的话可以对照时使用
USUAL = {"N": .05, "S": .08, "F": .025, "T": .025, "J": .015, "P": .015}


def _ahead(mine: list[bool], theirs: list[bool] | None, usual: float) -> tuple[float, float]:
    """某个特征，我比对方多多少（对数几率差）和它的误差。"""
    a, n = sum(mine) + 1, len(mine) + 2
    c, m = (sum(theirs) + 1, len(theirs) + 2) if theirs is not None else (usual * 200, 200)
    return math.log(a / (n - a) * (m - c) / c), 1 / a + 1 / (n - a) + 1 / c + 1 / (m - c)


def mbti(talks: dict[str, tuple[list[str], list[str]]], social: dict[str, float], marks: dict | None = None) -> dict | None:
    """talks：每个私聊里我说的话和对方说的话。marks：语义模型给每句话的标记（是否在谈工作学习、倾向哪一极、有没有流露情绪）。

    外放 / 内敛看行为。其余三对看说话方式，而且只和同一个聊天里的对方比：两个人聊的是同一件事，
    剩下的差别才属于我。谈工作学习的话、客客气气的聊天不参与，那是场合，不是性格。"""
    if sum(len(mine) for mine, _ in talks.values()) < 200:
        return None
    marks = marks or {}

    def casual(lines: list[str]) -> list[str]:
        return [t for t in lines if not (marks[t][0] if t in marks else WORKING.search(t))]
    pairs = []
    for mine, theirs in talks.values():
        own, other = casual(mine), casual(theirs)
        if len(own) < 30 or sum(bool(FORMAL.search(t)) for t in mine) / len(mine) > .15 or len(own) < len(mine) * .6:
            continue
        pairs.append((own, other if len(other) >= 30 else None))
    if not pairs:  # 没有合适的私人聊天，就把所有话合起来，和一般人比
        pairs = [([t for mine, _ in talks.values() for t in mine], None)]

    def more(has: Callable[[str], bool], usual: float) -> float:
        """各个聊天的差别按可靠程度加权平均；证据不足时向 0 收拢。"""
        each = [_ahead([has(t) for t in a], b and [has(t) for t in b], usual) for a, b in pairs]
        weights = [1 / (err + .15) for _, err in each]
        return sum(d * w for (d, _), w in zip(each, weights)) / (sum(weights) + 4)

    def lean(a: str, b: str, model: float) -> float:
        word = more(lambda t: bool(CUE_RX[a].search(t)), USUAL[a]) - more(lambda t: bool(CUE_RX[b].search(t)), USUAL[b])
        if not (marks and model):
            return 100 / (1 + math.exp(-1.2 * word))
        line = more(lambda t: a in marks.get(t, (0, ""))[1], .03) - more(lambda t: b in marks.get(t, (0, ""))[1], .03)
        return 100 / (1 + math.exp(-1.2 * (word * (1 - model) + line * model)))
    # 语义模型分不清“讲道理”和“聊技术”，所以道理只看用词；感受则看这句话有没有流露情绪，比找词可靠
    if marks:
        feeling = more(lambda t: bool(marks.get(t, (0, "", False))[2] or CUE_RX["F"].search(t)), .15) - more(lambda t: bool(CUE_RX["T"].search(t)), USUAL["T"])
        feel = 100 / (1 + math.exp(-1.2 * feeling))
    else:
        feel = lean("F", "T", 0)
    raw = [("E", "I", outgoing(**social)), ("N", "S", lean("N", "S", .35)), ("F", "T", feel), ("J", "P", lean("J", "P", .35))]
    axes = [[a, b, max(5, min(95, round(v)))] for a, b, v in raw]
    kind = "".join(a if v >= 50 else b for a, b, v in axes)
    return {"type": kind, "name": MBTI_NAMES[kind], "axes": axes}


def outgoing(opened: float, people: float, speak: float, focus: float, group: float | None) -> float:
    """外放程度：主动开口、一天聊几个人、说与听、话是不是只留给少数人、在群里说不说话。"""
    parts = [(opened, .3), (100 * people / (people + 3), .2), (speak, .1), (max(0, min(100, 50 + (65 - focus) * 1.5)), .2)]
    if group is not None:
        parts.append((100 * group / (group + 15), .2))
    return sum(v * w for v, w in parts) / sum(w for _, w in parts)


def portrait(data: list[Row], opened: int, limit: int) -> dict | None:
    """六条光谱。每个数值都是原始占比，不做与他人的比较，也不编造得分。"""
    sent = [(m, t) for m, t in data if m.me]
    private = [m for m, _ in data if not m.group]
    if len(sent) < 50 or not private:
        return None
    mine, _ = reply_gaps(by_chat([r for r in data if not r[0].group]), limit)
    top5 = sum(n for _, n in Counter(m.chat for m in private).most_common(5))
    axes = [
        ("open", opened),
        ("night", _pct(sum(t.hour >= 20 or t.hour < 6 for _, t in sent), len(sent))),
        ("focus", _pct(top5, len(private))),
        ("speak", _pct(sum(m.me for m in private), len(private))),
        ("fast", _pct(sum(g < 60 for g, _ in mine), len(mine))),
        ("media", _pct(sum(m.kind != "文字" for m, _ in sent), len(sent))),
    ]
    # 夜间窗口占全天 10/24≈42%，高于它才算偏向夜晚
    return {"axes": dict(axes), "night": axes[1][1] > 42, "open": opened >= 50}


def compare(every: list[Row], now: list[Row], year: int) -> dict | None:
    """与去年同期相比；去年记录没有覆盖同一段时间时不比较。"""
    lo, hi = now[0][1], now[-1][1]
    key = lambda t: (t.month, t.day)
    before = [(m, t) for m, t in every if t.year == year - 1 and key(lo) <= key(t) <= key(hi)]
    if not before or (before[0][1].date() - date(year - 1, 1, 1)).days > (lo.date() - date(year, 1, 1)).days + 7:
        return None

    def sums(rows):
        sent = [(m, t) for m, t in rows if m.me]
        return {"sent": len(sent), "chars": sum(length(m.text) for m, _ in sent if m.kind == "文字"),
                "active": len({t.date() for _, t in sent}),
                "talked": len({m.chat for m, _ in sent if not m.group})}
    return {"last": sums(before), "now": sums(now)}


# ---------- 大事记 ----------

def moments(data: list[Row], label: Label, latest: datetime | None,
            talk: dict | None, call: dict | None) -> list[dict]:
    sent = [(m, t) for m, t in data if m.me]
    if not sent:
        return []
    out = []
    m, t = sent[0]
    out.append({"type": "first", "at": t.isoformat(timespec="minutes"), "name": label(m.chat)})
    day, n = Counter(t.date() for _, t in sent).most_common(1)[0]
    out.append({"type": "busiest", "at": day.isoformat(), "n": n})
    wide: dict[date, set] = defaultdict(set)
    for m, t in sent:
        if not m.group:
            wide[t.date()].add(m.chat)
    if wide:
        day = max(wide, key=lambda d: len(wide[d]))
        if len(wide[day]) >= 3:
            out.append({"type": "widest", "at": day.isoformat(), "n": len(wide[day])})
    if latest:
        who = next(m.chat for m, t in sent if t == latest)
        out.append({"type": "latest", "at": latest.isoformat(timespec="minutes"), "name": label(who)})
    if talk:
        s = talk["densest"]
        out.append({"type": "marathon", "at": s["start"], "name": s["name"], "n": s["n"], "secs": s["secs"]})
    if call:
        c = call["longest"]
        out.append({"type": "call", "at": c["day"], "name": c["name"], "secs": c["secs"]})
    days = sorted({t.date() for _, t in sent})
    gap, a = max((((b - a).days - 1, a) for a, b in zip(days, days[1:])), default=(0, None))
    if gap >= 2:
        out.append({"type": "silent", "at": (a + timedelta(1)).isoformat(), "n": gap})
    return sorted(out, key=lambda x: x["at"])


# ---------- 趣味 ----------

# 春节、端午、七夕、中秋对应的公历日期（北京时间）；没有收录的年份只看固定日期的节日
LUNAR = {
    2011: ((2, 3), (6, 6), (8, 6), (9, 12)),
    2012: ((1, 23), (6, 23), (8, 23), (9, 30)),
    2013: ((2, 10), (6, 12), (8, 13), (9, 19)),
    2014: ((1, 31), (6, 2), (8, 2), (9, 8)),
    2015: ((2, 19), (6, 20), (8, 20), (9, 27)),
    2016: ((2, 8), (6, 9), (8, 9), (9, 15)),
    2017: ((1, 28), (5, 30), (8, 28), (10, 4)),
    2018: ((2, 16), (6, 18), (8, 17), (9, 24)),
    2019: ((2, 5), (6, 7), (8, 7), (9, 13)),
    2020: ((1, 25), (6, 25), (8, 25), (10, 1)),
    2021: ((2, 12), (6, 14), (8, 14), (9, 21)),
    2022: ((2, 1), (6, 3), (8, 4), (9, 10)),
    2023: ((1, 22), (6, 22), (8, 22), (9, 29)),
    2024: ((2, 10), (6, 10), (8, 10), (9, 17)),
    2025: ((1, 29), (5, 31), (8, 29), (10, 6)),
    2026: ((2, 17), (6, 19), (8, 19), (9, 25)),
    2027: ((2, 6), (6, 9), (8, 8), (9, 15)),
    2028: ((1, 26), (5, 28), (8, 26), (10, 3)),
    2029: ((2, 13), (6, 16), (8, 16), (9, 22)),
    2030: ((2, 3), (6, 5), (8, 5), (9, 12)),
}
# 太常见、无法代表一个人的字
COMMON = set("""别完带听周末的一是不了在人有我他这中大来上个国和也子时道说出而要于就下得可你年生自会那后能对着事其里所去行过家十用发天如然
作方成者多日都三小军二无同么经法当起与好看学进种将还分此心前面又定见只主没公从吗啊吧呢哦嗯呀嘛哈哇诶唉噢喔啦哪什怎谁她它们很太
开关更最再把被给让跟比到想知点话现真像才已刚直接今明昨早晚午刻候几两四五六七八九百千万第次些每各某样为因但如果或且虽则以及之间内外
高低长短新旧老少半全部等找叫问回做弄搞吃行觉应该须需另做意思情况东西地方可能不过然后其实还是就是这个那个我们你们他们什么怎么
号月块元分钟时秒您啥咋咯噶哒昂额呃嘿嗨喂咱俩谢收信发送图片视频语音链接文件""")


def festivals(year: int) -> list[tuple[str, date]]:
    days = [("元旦", date(year, 1, 1)), ("情人节", date(year, 2, 14)), ("劳动节", date(year, 5, 1)),
            ("儿童节", date(year, 6, 1)), ("国庆", date(year, 10, 1)), ("平安夜", date(year, 12, 24)),
            ("跨年夜", date(year, 12, 31))]
    if year in LUNAR:
        spring, dragon, qixi, moon = (date(year, m, d) for m, d in LUNAR[year])
        days += [("除夕", spring - timedelta(1)), ("春节", spring), ("端午", dragon), ("七夕", qixi), ("中秋", moon)]
    return sorted(days, key=lambda x: x[1])


def holiday_company(sent_private: list[Row], years: list[int], label: Label) -> list[dict]:
    """每个节日里，你私聊说话最多的人；多年时合并同名节日。"""
    per_day: dict[date, Counter] = defaultdict(Counter)
    for m, t in sent_private:
        per_day[t.date()][m.chat] += 1
    out = []
    for name, day in festivals(years[-1]):
        total = sum((per_day[d] for y in years for f, d in festivals(y) if f == name and d in per_day), Counter())
        if total:
            chat, n = total.most_common(1)[0]
            out.append({"festival": name, "day": day.isoformat(), "name": label(chat), "n": n, "people": len(total)})
    return out


def company(private: dict[str, list[Row]], label: Label, slot: Callable[[datetime], int], size: int,
            least: int = 5) -> list[dict | None]:
    """每个时段（月份 / 钟点）往来最多的人。"""
    count: list[Counter] = [Counter() for _ in range(size)]
    for chat, items in private.items():
        for _, t in items:
            count[slot(t)][chat] += 1
    out: list[dict | None] = []
    for c in count:
        if sum(c.values()) < least:
            out.append(None)
            continue
        chat, n = c.most_common(1)[0]
        out.append({"name": label(chat), "n": n, "share": _pct(n, sum(c.values()))})
    return out


def burst(private: dict[str, list[Row]], label: Label, window: int = 600) -> dict | None:
    """十分钟内往来最密集的一段。"""
    best = (0, None, None)
    for chat, items in private.items():
        left = 0
        for right, (m, _) in enumerate(items):
            while m.ts - items[left][0].ts > window:
                left += 1
            if right - left + 1 > best[0]:
                best = (right - left + 1, chat, items[left][1])
    n, chat, start = best
    return {"n": n, "name": label(chat), "at": start.isoformat(timespec="minutes")} if n >= 10 else None


def unison(private: dict[str, list[Row]], label: Label, window: int = 60) -> dict | None:
    """异口同声：一分钟内两个人发出一模一样的文字。"""
    hits: Counter = Counter()
    for chat, items in private.items():
        texts = [m for m, _ in items if m.kind == "文字" and len(m.text.strip()) >= 2]
        for i, a in enumerate(texts):
            for b in texts[i + 1:i + 8]:
                if b.ts - a.ts > window:
                    break
                if a.me != b.me and a.text.strip() == b.text.strip():
                    hits[chat] += 1
                    break
    if not hits:
        return None
    chat, n = hits.most_common(1)[0]
    return {"total": sum(hits.values()), "name": label(chat), "n": n}


def last_word(private: dict[str, list[Row]], label: Label, least: int = 10) -> dict | None:
    """谁总是等你说最后一句，谁总把最后一句留给自己。"""
    rates = []
    for chat, items in private.items():
        ends = [a.me for (a, _), (b, _) in zip(items, items[1:]) if b.ts - a.ts > SESSION_GAP] + [items[-1][0].me]
        if len(ends) >= least:
            rates.append((sum(ends) / len(ends), chat))
    if len(rates) < 2:
        return None
    hi, lo = max(rates), min(rates)
    return {"mine": {"name": label(hi[1]), "rate": round(hi[0] * 100)},
            "theirs": {"name": label(lo[1]), "rate": round((1 - lo[0]) * 100)}}


def hanzi(texts: list[str]) -> dict | None:
    """年度汉字：去掉常用虚字后，出现次数最多的那个字。"""
    count: Counter = Counter()
    for t in texts:
        count.update(c for c in clean_text(t) if "\u4e00" <= c <= "\u9fff" and c not in COMMON)
    top = count.most_common(6)
    return {"char": top[0][0], "n": top[0][1], "next": [c for c, _ in top[1:]]} if top and top[0][1] >= 10 else None


def distinctive(groups: list[list], vocab: list[str], top: int = 3, least: int = 3, once: bool = False) -> list[list]:
    """每组里，相比其他组明显更常出现的词。groups 的每一项是一次“场合”里出现过的词的集合。

    用对数似然检验判断是不是巧合，再按词的具体程度加权。once=True 时，一个词只归到它最突出的那一组。"""
    size, counts = [len(g) for g in groups], [Counter(w for s in g for w in s) for g in groups]
    ranked: list[list] = [[] for _ in groups]
    for w in vocab:
        hits = [c[w] for c in counts]
        total, found = sum(hits), []
        for i, c in enumerate(hits):
            rest, others = total - c, sum(size) - size[i]
            if c < least or not others:
                continue
            mean = total / (size[i] + others)
            if c / size[i] <= mean:
                continue
            keyness = 2 * (c * math.log(c / (mean * size[i])) + (rest * math.log(rest / (mean * others)) if rest else 0))
            found.append((keyness, i, c))
        for keyness, i, c in ([max(found)] if once and found else found):
            if keyness > SURE:
                ranked[i].append((keyness * weight(w), w, c))
    out = []
    for items in ranked:
        chosen: list = []
        for _, w, c in sorted(items, reverse=True):
            if not any(w in x or x in w for x, _ in chosen):
                chosen.append([w, c])
            if len(chosen) == top:
                break
        out.append(chosen)
    return out


def friend_words(texts: list[Row], vocab: list[str], label: Label, people: int = 6) -> list[dict]:
    """只对 TA 说的词：你对这位好友，比对其他人在更多的日子里说起的词。"""
    by: dict[str, dict] = defaultdict(lambda: defaultdict(set))
    lines: Counter = Counter()
    for m, t in texts:
        if not m.group:
            by[m.chat][t.date()].update(bag(m.text))
            lines[m.chat] += 1
    chats = [c for c, _ in lines.most_common()]
    rest = [s for c in chats[people:] for s in by[c].values()]
    found = distinctive([[*by[c].values()] for c in chats[:people]] + [rest], vocab)
    return [{"name": label(c), "words": w} for c, w in zip(chats[:people], found) if w]


def badges(s: dict, days: int, early: int) -> list[dict]:
    """勋章只看你自己达到的数字。line 里的 {name} 由页面替换，便于隐藏名字。"""
    axes = (s["portrait"] or {}).get("axes", {})
    kinds, best = dict(s["kinds"]), max(s["people"], key=lambda p: p["streak"], default=None)
    call, spoke = s["calls"], sum(g["sent"] for g in s["groups"])
    heard, texts = sum(g["recv"] for g in s["groups"]), s["textCount"]
    rules = [
        ("夜航员", s["nightCount"] >= 100, f"凌晨还醒着，说了 {s['nightCount']:,} 句话"),
        ("早鸟", early >= 30, f"{early} 个清晨，8 点前就开口"),
        ("全勤", s["activeDays"] >= days * .9, f"{s['activeDays']} 天，几乎从不缺席"),
        ("秒回", axes.get("fast", 0) >= 50, f"{axes.get('fast')}% 的回复不到一分钟"),
        ("长情", bool(best) and best["streak"] >= 14, f"和{{name}}连续聊了 {best['streak']} 天" if best else ""),
        ("电话粥", bool(call) and call["longest"]["secs"] >= 3600,
         f"和{{name}}一口气聊了 {call['longest']['secs'] / 3600:.1f} 小时" if call else ""),
        ("手速", bool(s["burst"]) and s["burst"]["n"] >= 40,
         f"十分钟，和{{name}}往来 {s['burst']['n']} 条" if s["burst"] else ""),
        ("小作文", s["maxLen"] >= 300, f"最长的一条，写了 {s['maxLen']:,} 字"),
        ("开心果", s["laugh"] >= 100, f"哈哈哈了 {s['laugh']:,} 次"),
        ("表情帝", kinds.get("表情包", 0) >= 500, f"甩出 {kinds.get('表情包', 0):,} 个表情包"),
        ("好声音", s["voiceCount"] >= 100, f"按住说话 {s['voiceCount']:,} 次"),
        ("好奇心", texts >= 200 and s["questions"] / texts >= .12, f"问出 {s['questions']:,} 个问题"),
        ("双语者", texts >= 200 and s["mixed"] / texts >= .08, f"{s['mixed']:,} 句话中英混搭"),
        ("默契", bool(s["unison"]) and s["unison"]["total"] >= 10,
         f"和{{name}}异口同声 {s['unison']['n']} 次" if s["unison"] else ""),
        ("潜水员", heard >= 1000 and spoke / (heard + spoke) <= .08, f"看了 {heard:,} 条群消息，只回 {spoke:,} 句"),
        ("后悔药", s["recalls"] >= 30, f"撤回了 {s['recalls']} 句话"),
        ("手气王", s["redRecv"] >= 30, f"拆开 {s['redRecv']} 个红包"),
        ("社牛", s["talked"] >= 50, f"和 {s['talked']} 位好友说过话"),
    ]
    who = {"长情": best and best["name"], "电话粥": call and call["longest"]["name"],
           "手速": s["burst"] and s["burst"]["name"], "默契": s["unison"] and s["unison"]["name"]}
    return [{"title": t, "line": line, "name": who.get(t)} for t, ok, line in rules if ok][:12]
