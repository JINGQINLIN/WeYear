"""把消息汇总成报告数据。结果只含统计数字、会话名和常用词，不含任何消息原文。"""
from __future__ import annotations

import re
from dataclasses import replace
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from statistics import mean, median

from . import insights, semantic
from .loader import Msg
from .names import MODES, SHOW, core, hide, initials
from .words import emojis, forget, keywords, learn, length

NEW_TALK = 6 * 3600      # 静默超过 6 小时后的第一条，算“主动开启话题”
REPLY_LIMIT = 12 * 3600  # 超过 12 小时不算作回复
# 可选的分析角度：键 -> 不选时要清空的字段。清空后既不展示，也不会写进报告文件
MODULES: dict[str, tuple[str, ...]] = {
    "portrait": ("portrait",),
    "mbti": ("mbti",),
    "year": ("surges", "moments", "monthCompany", "holidays"),
    "rhythm": ("spans", "hourCompany"),
    "people": ("compass", "highlights", "lastWord"),
    "circles": ("circles", "arrivals"),
    "talks": ("sessions", "replies", "burst", "unison"),
    "words": ("words", "emojis", "monthWords", "friendWords", "phrases", "hanzi"),
    "topics": ("topics",),
    "moods": ("moods",),
    "fun": ("badges",),
    "more": ("groups", "calls"),
}
QUESTION = re.compile(r"[?？]")
EXCLAIM = re.compile(r"[!！]")
LATIN = re.compile(r"[A-Za-z]{2,}")
HAN = re.compile(r"[\u4e00-\u9fff]")


def _streak(days) -> tuple[int, date | None]:
    best, cur, end, prev = 0, 0, None, None
    for d in sorted(days):
        cur = cur + 1 if prev and d - prev == timedelta(1) else 1
        if cur > best:
            best, end = cur, d
        prev = d
    return best, end


def _longest_gap(days: list[date]) -> tuple[int, date | None]:
    best, start = 0, None
    for a, b in zip(days, days[1:]):
        if (b - a).days > best:
            best, start = (b - a).days, a
    return best, start


def available_years(msgs: list[Msg]) -> Counter:
    return Counter(datetime.fromtimestamp(m.ts).year for m in msgs if m.kind != "系统")


# 需要读取聊天文字的角度；其中后两个还要用到语义模型
ALL_YEARS = 0  # 传给 year，表示统计全部年份
TEXT_MODULES = {"mbti", "words", "topics", "moods"}
MODEL_MODULES = {"topics", "moods"}


def analyze(msgs: list[Msg], year: int, show_names: str = SHOW, top: int = 10, *,
            modules: Iterable[str] | None = None, months: tuple[int, int] = (1, 12), groups_too: bool = True,
            read_text: bool = True, use_model: bool = True,
            progress: Callable[[float, str], None] = lambda _f, _t: None) -> dict:
    """year 可为 ALL_YEARS；months 为起止月份（含两端），全部年份时不起作用。

    progress 收到 0–1 的进度和当前在做的事。

    read_text=False 时，聊天文字在统计开始前就被丢弃，任何指标都接触不到内容；
    use_model=False 时不加载语义模型。"""
    use_model = use_model and read_text and semantic.available()
    chosen = [k for k in MODULES if (modules is None or k in set(modules))
              and (read_text or k not in TEXT_MODULES) and (use_model or k not in MODEL_MODULES)]
    if not chosen:
        raise ValueError("请至少选择一个分析角度")
    with_words = "words" in chosen
    if not read_text:  # 系统提示（如“撤回了一条消息”）不是聊天内容，仍需用来计数
        msgs = [m if m.kind == "系统" or not m.text else replace(m, text="") for m in msgs]
    if not groups_too:
        msgs = [m for m in msgs if not m.group]
    progress(0, "翻开聊天记录")
    every = [(m, datetime.fromtimestamp(m.ts)) for m in msgs]
    if year == ALL_YEARS:
        seen = sorted({t.year for m, t in every if m.kind != "系统"})
        if not seen:
            raise ValueError("没有聊天消息")
        years, months = list(range(seen[0], seen[-1] + 1)), (1, 12)
        year = years[-1]
    else:
        years = [year]
    many = len(years) > 1  # 多年：按年、按季度归并；单年：按月
    allm = [(m, t) for m, t in every if years[0] <= t.year <= year and months[0] <= t.month <= months[1]]
    data = [(m, t) for m, t in allm if m.kind != "系统"]
    if not data:
        raise ValueError(f"{year} 年 {months[0]}–{months[1]} 月没有聊天消息")
    sysm = [(m, t) for m, t in allm if m.kind == "系统"]

    sent = [(m, t) for m, t in data if m.me]
    private = [(m, t) for m, t in data if not m.group]
    day_sent = Counter(t.date() for _, t in sent)
    texts = [m.text for m, _ in sent if m.kind == "文字" and m.text]

    # ---- 时间与习惯 ----
    grid = [[0] * 24 for _ in range(7)]
    for _, t in sent:
        grid[t.weekday()][t.hour] += 1
    weekday = [sum(grid[d]) for d in range(7)]
    hours = [sum(grid[d][h] for d in range(7)) for h in range(24)]
    weekend = sum(weekday[5:])
    slots = [str(y) for y in years] if many else [str(i) for i in range(1, 13)]
    ticks = [f"{y} Q{q}" for y in years for q in range(1, 5)] if many else slots

    def slot(t: datetime) -> int:
        return t.year - years[0] if many else t.month - 1

    def tick(t: datetime) -> int:
        return (t.year - years[0]) * 4 + (t.month - 1) // 3 if many else t.month - 1
    month_sent, month_recv = Counter(), Counter()
    for m, t in private:
        (month_sent if m.me else month_recv)[slot(t)] += 1

    # ---- 语言风格 ----
    kinds = Counter(m.kind for m, _ in sent)
    lens = [length(t) for t in texts]
    chars = sum(lens)
    questions = sum(bool(QUESTION.search(t)) for t in texts)
    exclaims = sum(bool(EXCLAIM.search(t)) for t in texts)
    mixed = sum(bool(LATIN.search(t) and HAN.search(t)) for t in texts)
    laugh = sum(len(re.findall(r"哈{2,}|hhh+|233+", t, re.I)) for t in texts)

    # ---- 互动与仪式感 ----
    def kcount(kind, me):
        return sum(1 for m, _ in data if m.kind == kind and m.me == me)
    recalls = sum(1 for m, _ in sysm if m.me and "撤回" in m.text)
    pats = sum(1 for m, _ in data if m.kind == "戳一戳")

    # ---- 按会话聚合 ----
    progress(.2, "认出每一位朋友")
    chats: dict[str, list] = defaultdict(list)
    for m, t in data:
        chats[m.chat].append((m, t))

    # 会话名统一从 label 取，隐藏方式只在这里决定
    if show_names not in MODES:
        raise ValueError(f"名字显示方式只能是：{'、'.join(MODES)}")
    names = {m.chat: m.name for m, _ in every}
    label = {c: hide(n, show_names) for c, n in names.items()}.__getitem__

    people, groups, my_replies = [], [], []
    all_starts = all_mine = 0
    for chat, items in chats.items():
        first = items[0][0]
        mine = sum(m.me for m, _ in items)
        tot = len(items)
        if first.group:
            groups.append({"name": label(chat), "sent": mine, "recv": tot - mine,
                           "days": len({t.date() for _, t in items})})
            continue
        starts = my_starts = 0
        mine_gap, their_gap, prev = [], [], None
        h1 = h2 = night = 0
        for m, t in items:
            gap = m.ts - prev.ts if prev else NEW_TALK + 1
            if gap > NEW_TALK:
                starts += 1
                my_starts += m.me
            if prev and m.me != prev.me and gap <= REPLY_LIMIT:
                (mine_gap if m.me else their_gap).append(gap)
            if t.month <= 6:
                h1 += 1
            else:
                h2 += 1
            night += t.hour < 6
            prev = m
        my_replies += mine_gap
        all_starts += starts
        all_mine += my_starts
        by_tick = Counter(tick(t) for _, t in items)
        days = sorted({t.date() for _, t in items})
        daycount = Counter(t.date() for _, t in items)
        peak_day, peak = daycount.most_common(1)[0]
        trend = round((h2 - h1) / max(h1, h2) * 100) if (h1 or h2) else 0
        people.append({"name": label(chat), "sent": mine, "recv": tot - mine, "total": tot,
                       "days": len(days), "streak": _streak(days)[0],
                       "myStart": round(my_starts / starts * 100) if starts else 0,
                       "myReply": round(median(mine_gap)) if mine_gap else None,
                       "theirReply": round(median(their_gap)) if their_gap else None,
                       "peak": peak, "peakDay": peak_day.isoformat(),
                       "h1": h1, "h2": h2, "trend": trend, "starts": starts,
                       "months": [by_tick[i] for i in range(len(ticks))],
                       "night": round(night / tot * 100), "gap": _longest_gap(days)[0]})

    last_month = data[-1][1].month
    talked = sum(1 for p in people if p["sent"])
    spoke_groups = sum(1 for g in groups if g["sent"])
    people.sort(key=lambda p: -p["total"])
    groups = sorted((g for g in groups if g["sent"]), key=lambda g: -g["sent"])

    # ---- 关系亮点 ----
    # 上下半年都基本完整时，冷暖变化才有意义
    whole = not many and months[0] <= 3 and last_month >= 10
    sizable = [p for p in people if whole and p["total"] >= 40 and p["h1"] and p["h2"]]
    warmest = max(sizable, key=lambda p: p["trend"], default=None)
    coolest = min(sizable, key=lambda p: p["trend"], default=None)
    night_ppl = [p for p in people if p["total"] >= 30]
    nightie = max(night_ppl, key=lambda p: p["night"], default=None)
    repliers = [p for p in people if p["myReply"] is not None and p["total"] >= 30]
    fastest = min(repliers, key=lambda p: p["myReply"], default=None)

    def pick(p, *keys):
        return {k: p[k] for k in keys} if p else None
    highlights = {
        "warmest": pick(warmest, "name", "trend", "h1", "h2"),
        "coolest": pick(coolest, "name", "trend", "h1", "h2") if coolest and coolest["trend"] < 0 else None,
        "nightFriend": pick(nightie, "name", "night", "total") if nightie and nightie["night"] >= 25 else None,
        "fastest": pick(fastest, "name", "myReply"),
    }

    night_sent = [t for _, t in sent if t.hour < 6]
    latest = max(night_sent, key=lambda t: (t.hour + 6) % 24 * 3600 + t.minute * 60, default=None)
    streak = _streak(day_sent)[0]
    busiest = day_sent.most_common(1)[0] if day_sent else None
    first_t, last_t = data[0][1], data[-1][1]

    # ---- 进阶洞察 ----
    chats_private = {c: v for c, v in chats.items() if not v[0][0].group}
    text_rows = [(m, t) for m, t in sent if m.kind == "文字" and m.text]
    progress(.35, "听你常说的话")
    if with_words:
        learn(texts)
    vocab = keywords(texts, top=6000) if with_words else []
    # 好友或群的名字可能本身就是高频词：隐藏名字时去掉，否则标记出来供画报避开
    known = [n.lower() for n in names.values()]
    name_words = {w for w, _ in vocab if any(w in k or (len(k) >= 2 and k in w) for k in known)}
    if show_names != SHOW:
        vocab = [(w, n) for w, n in vocab if w not in name_words]
    vocab_words = [w for w, _ in vocab]
    meaning = None
    talks = {}
    if {"mbti", "moods"} & set(chosen):  # 每个私聊里双方说的话，均匀抽样；只在内存里用
        for c, items in chats.items():
            if not items[0][0].group:
                both = [[semantic.tidy(m.text) for m, _ in items if m.me == me and m.kind == "文字" and m.text] for me in (True, False)]
                if len(both[0]) >= 30:
                    talks[c] = tuple(v[::max(1, -(-len(v) // n))] for v, n in zip(both, (1500, semantic.MAX_HEARD)))
    if use_model and {*MODEL_MODULES, "mbti"} & set(chosen):
        meaning = semantic.understand(text_rows, label, lambda f: progress(.4 + f * .3, "理解你说的话"),
                                      {c: v[1] for c, v in talks.items()})
        if meaning and meaning["moods"]:
            meaning["moods"]["friends"] = insights.happiest(talks, meaning["feel"], label)
    progress(.7, "寻找你们的默契")
    spans = insights.day_spans(sent)
    faces: dict = defaultdict(set)
    for m, t in sent:
        if not m.group:
            faces[t.date()].add(m.chat)
    a_day = mean(len(v) for v in faces.values()) if faces else 0
    talk = insights.sessions(chats_private, label)
    call = insights.calls(chats_private, label)
    day_recv = Counter(t.date() for m, t in private if not m.me)

    stats = {
        "year": year, "years": years, "title": f"{years[0]}–{year}" if many else str(year),
        "slots": slots, "ticks": ticks, "names": show_names, "months12": list(months), "modules": chosen,
        "from": first_t.date().isoformat(), "to": last_t.date().isoformat(),
        # 总览
        "sent": len(sent), "recvPrivate": sum(not m.me for m, _ in private),
        "recvGroup": sum(m.group and not m.me for m, _ in data),
        "chars": chars, "activeDays": len(day_sent), "talked": talked, "spokeGroups": spoke_groups,
        "streak": streak,
        "voiceCount": kinds["语音"],
        "callSecs": round(sum(m.secs for m, _ in private if m.kind == "通话")),
        "myReply": round(median(my_replies)) if my_replies else None,
        # 时间与习惯
        "daily": {d.isoformat(): n for d, n in sorted(day_sent.items())},
        "grid": grid, "weekday": weekday, "hours": hours,
        "weekend": weekend,
        "months": [[month_sent[i], month_recv[i]] for i in range(len(slots))],
        "busiest": {"day": busiest[0].isoformat(), "n": busiest[1]} if busiest else None,
        "latest": latest.isoformat(timespec="minutes") if latest else None, "nightCount": len(night_sent),
        # 语言风格
        "kinds": kinds.most_common(8),
        "words": vocab[:15], "emojis": emojis(texts).most_common(12),
        "avgLen": round(mean(lens), 1) if lens else 0, "maxLen": max(lens, default=0),
        "textCount": len(texts), "questions": questions, "exclaims": exclaims,
        "laugh": laugh, "mixed": mixed,
        # 互动与仪式感
        "redSent": kcount("红包", True), "redRecv": kcount("红包", False),
        "transSent": kcount("转账", True), "transRecv": kcount("转账", False),
        "recalls": recalls, "pats": pats,
        # 关系
        "people": people[:top], "groups": groups[:top],
        "highlights": highlights,
        # 进阶洞察
        "dailyRecv": {d.isoformat(): n for d, n in sorted(day_recv.items())},
        "portrait": insights.portrait(data, round(all_mine / all_starts * 100) if all_starts else 0, REPLY_LIMIT),
        "compare": None if many else insights.compare([(m, t) for m, t in every if m.kind != "系统"], data, year),
        "surges": insights.surges(sent, label),
        "spans": spans,
        "compass": [{k: p[k] for k in ("name", "sent", "recv", "total", "myStart", "starts", "days")}
                    for p in people if p["total"] >= 30 and p["starts"] >= 5 and p["sent"] and p["recv"]][:30],
        "circles": insights.circles(chats_private),
        "arrivals": insights.arrivals(
            insights.by_chat([(m, t) for m, t in every if t.year <= year and not m.group and m.kind != "系统"]),
            years, last_t.date(), label),
        "sessions": talk, "calls": call, "replies": insights.replies(chats_private, REPLY_LIMIT),
        "phrases": insights.phrases(text_rows, label),
        "monthWords": insights.slot_words(text_rows, vocab_words, slot, len(slots)),
        "moments": insights.moments(data, label, latest, talk, call),
        "topics": meaning and meaning["topics"], "moods": meaning and meaning["moods"],
        "mbti": insights.mbti(talks, {
            "opened": all_mine / all_starts * 100 if all_starts else 50, "people": a_day,
            "speak": sum(m.me for m, _ in private) / max(1, len(private)) * 100,
            "focus": sum(p["total"] for p in people[:5]) / max(1, len(private)) * 100,
            "group": sum(m.group for m, _ in sent) / max(1, len(sent)) * 100 if groups_too else None,
        }, meaning and meaning["marks"]) if "mbti" in chosen else None,
        # 趣味
        "monthCompany": insights.company(chats_private, label, slot, len(slots)),
        "hourCompany": insights.company(chats_private, label, lambda t: t.hour, 24),
        "holidays": insights.holiday_company([(m, t) for m, t in sent if not m.group], years, label),
        "burst": insights.burst(chats_private, label), "unison": insights.unison(chats_private, label),
        "lastWord": insights.last_word(chats_private, label),
        "hanzi": insights.hanzi(texts) if with_words else None,
        "friendWords": insights.friend_words(text_rows, vocab_words, label),
        "nameWords": sorted(name_words) if show_names == SHOW else [],
        # 供画报和视频在本机切换隐藏方式；名字已隐藏时不再携带任何原名
        "short": {n: [core(n), initials(n)] for n in {names[c] for c in chats}} if show_names == SHOW else {},
    }
    progress(.9, "写下最后一页")
    early = len({t.date() for _, t in sent if 5 <= t.hour < 8})
    stats["badges"] = insights.badges(stats, (last_t.date() - first_t.date()).days + 1, early)
    for key, fields in MODULES.items():
        if key not in chosen:
            for field in fields:
                stats[field] = [] if isinstance(stats[field], list) else None
    forget()
    progress(1, "完成")
    return stats
