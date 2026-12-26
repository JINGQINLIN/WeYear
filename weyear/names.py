"""名字怎么显示，由两个选择决定：写原名还是首字母，遮住哪一部分。

            不遮      遮末位    只留首位
    原名    沈知意    沈知*     沈**
    首字母  SZY       SZ*       S**
    全部遮住时都是 ***。
"""
from __future__ import annotations

import re

from pypinyin import Style, lazy_pinyin

SHOW, INITIAL, HIDDEN = "name", "initial", "hidden"
MODES = (SHOW, "name-last", "name-first", INITIAL, "initial-last", "initial-first", HIDDEN)
MASK = "***"
LIMIT = 4        # 隐藏后最多保留几位
# 多音字交给 pypinyin 按词判断；它不认识姓氏的特殊读法，这里补上
SURNAMES = {"曾": "Z", "单": "S", "解": "X", "查": "Z", "仇": "Q", "区": "O", "朴": "P", "盖": "G", "翟": "Z",
            "冼": "X", "覃": "Q", "缪": "M", "乐": "Y", "召": "S", "尉": "Y", "种": "C", "石": "S"}


def core(name: str) -> str:
    """名字里能代表这个人的那一段：遇到 @、空格、表情等符号就截断，最多四个字。

    小明@公司 → 小明，🌙月亮🌙 → 月亮，wang.lei → wang。"""
    found = re.search(r"[^\W_]+", name)
    return found[0][:LIMIT] if found else ""


def initials(name: str) -> str:
    """沈知意 → SZY，徒步搭子阿岳 → TBDZ，Leo → LEO；没有文字时用星号。"""
    word = core(name)
    out = lazy_pinyin(word, style=Style.FIRST_LETTER, errors=list, strict=False)
    if word[:1] in SURNAMES:
        out[0] = SURNAMES[word[0]]
    return "".join(c[:1] for c in out).upper() or MASK


def hide(name: str, mode: str) -> str:
    if mode == SHOW:
        return name
    style, _, cover = mode.partition("-")
    word = initials(name) if style == INITIAL else core(name)
    if mode == HIDDEN or not word or word == MASK:
        return MASK
    if cover == "last":
        return word[:max(1, len(word) - 1)] + "*"
    if cover == "first":
        return word[0] + "*" * max(1, len(word) - 1)
    return word
