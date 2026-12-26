"""用刁钻的虚构数据生成一批报告，供 check_pages.mjs 在真实浏览器里逐个打开。

用法：python tests/edge_cases.py <输出文件夹>"""
from __future__ import annotations

import random
import sys
import traceback
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from weyear.analyze import ALL_YEARS, MODULES, analyze
from weyear.loader import Msg, tidy
from weyear.pipeline import save

NASTY = ["</script><script>alert(1)</script>", "__DATA__ __APP__", "${1+1} $& \\u0000 `", "🌙🌙", "\ud83d坏掉的表情",
         "超" * 60, '"引号\'<b>&amp;', "\u202e倒过来", "a\x00b\x1f", "   "]


def chat(name, start, n, *, me=.5, group=False, step=300, kinds=("文字",), seed=1, texts=("晚上吃火锅吗", "好累啊", "哈哈哈", "明天开会？")):
    r = random.Random(repr((name, seed)))
    t = start
    out = []
    for _ in range(n):
        t += timedelta(seconds=r.expovariate(1 / step) + 1)
        kind = r.choice(kinds)
        out.append(Msg(name + ("#" if group else ""), name, group, r.random() < me, int(t.timestamp()), kind,
                       r.choice(texts) if kind == "文字" else "", 30 if kind in ("语音", "通话") else 0))
    return out


D = datetime
MIX = ("文字", "文字", "文字", "图片", "语音", "通话", "表情包", "红包", "转账", "戳一戳", "系统", "其他")
CASES = {
    "一条消息": (chat("甲", D(2026, 5, 1), 1, me=1), {}),
    "两条消息": (chat("甲", D(2026, 5, 1), 2), {}),
    "从未说话": (chat("甲", D(2026, 1, 5), 400, me=0), {}),
    "只有自己": (chat("甲", D(2026, 1, 5), 400, me=1), {}),
    "只有群聊": (chat("群", D(2026, 1, 5), 900, group=True, step=9000), {}),
    "只有图片": (chat("甲", D(2026, 1, 5), 500, kinds=("图片", "表情包"), step=9000), {}),
    "全部类型": (chat("甲", D(2026, 1, 5), 3000, kinds=MIX, step=8000), {}),
    "刁钻名字": ([m for i, n in enumerate(NASTY) for m in chat(n, D(2026, 1 + i, 1), 300, step=5000, texts=NASTY)], {}),
    "离谱时间": (chat("甲", D(2026, 3, 1), 300) + [Msg("甲", "甲", False, True, ts, "文字", "x") for ts in
                                               (0, -1, -10**12, 10**15, 2**63, 1, int(D(1999, 1, 1).timestamp()), int(D(2999, 1, 1).timestamp()))], {"year": ALL_YEARS}),
    "闰年": (chat("甲", D(2024, 1, 1), 3000, step=10000), {"year": 2024}),
    "十二年": ([m for y in range(2014, 2027) if y != 2019 for m in chat(f"友{y % 5}", D(y, 2, 1), 700, step=30000, seed=y)], {"year": ALL_YEARS}),
    "跨年边界": (chat("甲", D(2025, 12, 31, 23, 50), 60, step=30), {"year": 2026}),
    "只看二月": (chat("甲", D(2026, 1, 1), 3000, step=10000), {"months": (2, 2)}),
    "同名好友": ([Msg(f"id{k}", "小明", False, m.me, m.ts + k, m.kind, m.text) for k in range(4) for m in chat("x", D(2026, 1, 5), 300, step=9000)], {}),
    "三百好友": ([m for k in range(300) for m in chat(f"好友{k}", D(2026, 1, 1) + timedelta(days=k), 20 + k % 40)], {}),
    "不读文字": (chat("甲", D(2026, 1, 5), 2000, kinds=MIX, step=9000), {"read_text": False}),
}
BIG = [m for k in range(6) for m in chat(f"友{k}", D(2026, 1, 1), 800, kinds=MIX, step=36000)] + chat("群", D(2026, 1, 1), 500, group=True, step=60000)
for key in MODULES:
    CASES[f"单选_{key}"] = (BIG, {"modules": [key]})
for mode in ("name-last", "name-first", "initial", "initial-last", "initial-first", "hidden"):
    CASES[f"名字_{mode}"] = (BIG, {"show_names": mode})


def main(out: Path) -> int:
    bad = 0
    for name, (msgs, options) in CASES.items():
        try:
            page = save(analyze(tidy(msgs), options.pop("year", 2026), **options), out / name)
            page.replace(out / f"{name}.html")
        except Exception as e:
            bad += 1
            where = traceback.extract_tb(e.__traceback__)[-1]
            print(f"✗ {name}: {type(e).__name__}: {str(e)[:90]}  @{Path(where.filename).name}:{where.lineno}")
    print(f"生成 {len(CASES) - bad}/{len(CASES)}")
    return bad


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(bool(main(Path(sys.argv[1]))))
