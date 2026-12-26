"""分词、常用词与表情。用 jieba 按词典切分并按词性取实词；没装时退回内置的统计分词。"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from functools import cache

STOP = set("""的 了 是 我 你 他 她 它 在 有 和 就 都 也 不 吗 吧 呢 啊 哦 嗯 这 那 我们 你们 他们 她们 这个 那个 这样 那样
什么 怎么 一个 一下 可以 没有 不是 就是 还是 但是 因为 所以 然后 现在 如果 或者 而且 不过 已经 应该 可能 觉得 知道 时候 这么
那么 这里 那里 自己 还有 只是 真的 不会 不能 不用 不要 是不是 有没有 的话 一点 有点 一样 其实 感觉 这种 那种 为什么 怎么样
上次 下次 转给 会儿 整个 本来 直接 继续 不好 不到 来得及 特别 非常 肯定 发现 准备
最近 起来 问题 事情 东西 样子 有人 别人 大家 出去 进去 看到 看看 说话 告诉 需要 开始 有时候 差不多 不行 不想 可能性 没有人 太好了 没事 没问题 行吧
今年 明年 去年 今天 明天 昨天 今晚 晚上 早上 下午 中午 几点 刚才 之后 之前 以后 时间 不错 收到 出来 起来 过来 回来 一起 一直
我也 我就 我在 我是 你是 你的 我的 他的 她的 也是 都是 是的 好的 不知道 有个 有的 就行 也不 我不 你在 我还 我都 你也 了吗 了吧 的吗 是我 是你 不了 来了 去了""".split())
EDGE = set("的了是我你他她它在就都也吗吧呢啊哦嗯这那和很还又把被给让跟说要会能不有个")
HAN = re.compile(r"[\u4e00-\u9fff]+")
BRACKET = re.compile(r"\[[\u4e00-\u9fffA-Za-z]{1,8}\]")
UNI_EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
LATIN = re.compile(r"(?<![A-Za-z])[A-Za-z]{3,15}(?![A-Za-z])")
URL = re.compile(r"https?://\S+|www\.\S+")


def emojis(texts) -> Counter:
    c = Counter()
    for t in texts:
        c.update(BRACKET.findall(t))
        c.update(UNI_EMOJI.findall(t))
    return c


def clean_text(text: str) -> str:
    """去掉链接和 [表情] 文字，避免它们混进词频。"""
    return BRACKET.sub(" ", URL.sub(" ", text))


# 词典里粘在一起的常见搭配，拆开才能数到真正的词；以及词典没有的聊天用语
SPLIT = "那本书 这本书 吃火锅 有点累 我刚 不想 想要 要不要 能不能 会不会 好不好 对不对 行不行 看一看 说一声".split()
CHAT_WORDS = """笑死 上号 摸鱼 内卷 躺平 打卡 种草 踩雷 绝了 离谱 上头 破防 追剧 开黑 剧本杀 密室 脱口秀 奶茶 螺蛳粉 麻辣烫 小龙虾
外卖 快递 地铁 高铁 民宿 表情包 双十一 年会 团建 需求 复盘 排期 周报 甲方 露营 徒步 citywalk""".split()
CONTENT = ("n", "v", "a", "i", "l", "j", "z", "s", "t", "eng", "x")  # 名词、动词、形容词、成语、习语、简称、状态词、处所、时间
PARTS = ("n", "v", "a", "b", "j", "x", "g", "z", "s", "i", "l")   # 可以拼成新词的词性
LOOSE = set("好大小多少有是来去吃看买想做打到说要很太真人天点")  # 搭配太自由的单字，不参与拼新词
SKIP = {"vshi", "vyou", "uj", "x", "tg"}


@cache
def _jieba():
    try:
        import jieba
        import jieba.posseg as tagger
    except ImportError:
        return None
    jieba.setLogLevel(60)
    jieba.initialize()
    for w in SPLIT:
        jieba.del_word(w)
    for w in CHAT_WORDS:
        jieba.add_word(w, tag="n")
    return tagger


_learned: set[str] = set()   # 这份聊天里特有的词（游戏、地名、绰号……），词典里没有


@cache
def _cut(text: str) -> tuple[tuple[str, str], ...]:
    """按词典切成（词, 词性）。关闭新词猜测：它会把“我刚”“带相机”粘成一个词。"""
    return tuple((w.word, w.flag) for w in _jieba().cut(clean_text(text), HMM=False))


def learn(texts: list[str]) -> set[str]:
    """从聊天里认出词典没有的词。

    词典会把“黑神话”切成“黑 / 神话”。如果相邻两三段总是一起出现、其中一段离开对方就很少出现，
    而且前后搭配多样，就把它们当成一个词。只看不重复的句子，避免一句话刷屏造成误判。"""
    _learned.clear()
    tokens.cache_clear()
    if _jieba() is None:
        return _learned
    single: Counter = Counter()
    pairs: Counter = Counter()
    left, right = defaultdict(set), defaultdict(set)
    for i, t in enumerate(dict.fromkeys(texts)):
        cut = _cut(t)
        single.update(w for w, _ in cut)
        ok = [bool(HAN.fullmatch(w)) and f.startswith(PARTS) and w not in STOP and w not in LOOSE for w, f in cut]
        for n in (2, 3):
            for j in range(len(cut) - n + 1):
                if all(ok[j:j + n]):
                    part = tuple(w for w, _ in cut[j:j + n])
                    if len("".join(part)) <= 6 and any(len(w) == 1 for w in part):
                        pairs[part] += 1
                        left[part].add(cut[j - 1][0] if j else -i)
                        right[part].add(cut[j + n][0] if j + n < len(cut) else -i)
    for part, n in pairs.items():
        bound = max(n / single[w] for w in part)     # 最离不开对方的那一段，有多少次出现在这个词里
        if n >= 4 and bound >= .6 and len(left[part]) >= 3 and len(right[part]) >= 3:
            _learned.add("".join(part))
    return _learned


@cache
def _kinds() -> dict[str, str]:
    return {}


@cache
def tokens(text: str) -> tuple[str, ...]:
    """一句话里的实词（两个字以上，或三个字母以上的英文），已去掉链接、表情和虚词。"""
    english = [w.lower() for w in LATIN.findall(clean_text(text))]
    han: list[str] = []
    cut = _cut(text) if _jieba() is not None else ()
    i = 0
    while i < len(cut):
        for n in (3, 2):
            word = "".join(w for w, _ in cut[i:i + n])
            if len(cut) - i >= n and word in _learned:
                _kinds()[word] = "nz"
                break
        else:
            n, (word, flag) = 1, cut[i]
            if not (len(word) >= 2 and HAN.fullmatch(word) and flag.startswith(CONTENT) and flag not in SKIP):
                word = ""
            elif word not in _kinds():
                _kinds()[word] = flag
        if word:
            han.append(word)
        i += n
    return tuple(w for w in han + english if w not in STOP and len(set(w)) > 1)


def weight(word: str) -> float:
    """这个词有多“具体”。能代表一段日子的多是事物和地点，动作次之，形容词最弱。"""
    flag = _kinds().get(word, "n")
    return 1.25 if flag in ("ns", "nz", "nt") else 1. if flag[0] in "nsje" else .9 if flag[0] in "il" else .75 if flag == "vn" else .5 if flag[0] == "v" else .35


def forget() -> None:
    """清空分词缓存与学到的词：里面有聊天文字，用完即清。"""
    _learned.clear()
    for f in (tokens, _cut, _kinds):
        f.cache_clear()


def keywords(texts: list[str], top: int = 15) -> list[tuple[str, int]]:
    total: Counter = Counter()
    for t in texts:
        total.update(tokens(t))
    if _jieba() is None:
        found = _discover([run for t in texts for run in HAN.findall(clean_text(t))])
        total += Counter({w: n for w, n in found.items() if w not in STOP and len(set(w)) > 1})
        _learned.update(total)
    return [(w, n) for w, n in total.most_common() if n >= 3][:top]


def bag(text: str) -> frozenset[str]:
    """一句话里出现过的词。没有词典时，用已经发现的词逐个去找。"""
    if _jieba() is not None:
        return frozenset(tokens(text))
    text = clean_text(text).lower()
    return frozenset(w for w in _learned if w in text)


def _discover(runs: list[str]) -> Counter:
    """按凝固度（字是否总在一起）和自由度（左右搭配是否多样）找词。"""
    grams, left, right = Counter(), defaultdict(Counter), defaultdict(Counter)
    for i, r in enumerate(runs):
        for n in range(1, 5):
            for j in range(len(r) - n + 1):
                g = r[j:j + n]
                grams[g] += 1
                if n > 1:
                    # 句子边界视为互不相同的邻居
                    left[g][r[j - 1] if j else i] += 1
                    right[g][r[j + n] if j + n < len(r) else -i - 1] += 1
    chars = sum(n for g, n in grams.items() if len(g) == 1) or 1
    low = max(4, chars // 50000)

    def entropy(c: Counter) -> float:
        s = sum(c.values())
        return -sum(v / s * math.log(v / s) for v in c.values())

    found = {}
    for g, n in grams.items():
        if len(g) < 2 or n < low or g[0] in EDGE or g[-1] in EDGE:
            continue
        cohesion = min(n * chars / (grams[g[:k]] * grams[g[k:]]) for k in range(1, len(g)))
        if cohesion >= 15 and min(entropy(left[g]), entropy(right[g])) >= 1.0:
            found[g] = n
    # 长词已覆盖大部分出现次数时，去掉其中的短片段。
    # 先统一记录待删除项，避免一个长词把另一个长词需要的短词提前删掉。
    remove = set()
    for g in sorted(found, key=len, reverse=True):
        for n in range(2, len(g)):
            for j in range(len(g) - n + 1):
                part = g[j:j + n]
                if part in found and found[g] >= found[part] * 0.6:
                    remove.add(part)
    for part in remove:
        found.pop(part, None)
    return Counter(found)


def length(text: str) -> int:
    """字数：不计链接、[表情] 代码和空白。"""
    return len(re.sub(r"\s", "", clean_text(text)))
