"""命令行：python -m weyear --cli [聊天记录文件夹或文件]"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .analyze import ALL_YEARS, MODULES
from .loader import LoadError
from .pipeline import generate


def _months(text: str) -> tuple[int, int]:
    try:
        lo, _, hi = text.partition("-")
        a, b = int(lo), int(hi or lo)
    except ValueError:
        a = b = 0
    if not 1 <= a <= b <= 12:
        raise argparse.ArgumentTypeError("月份写成 1-12 或 3-8 这样的范围")
    return a, b


def main(argv: list[str]) -> int:
    # 打包成窗口程序后没有控制台
    sys.stdout = sys.stdout or open(os.devnull, "w", encoding="utf-8")
    sys.stderr = sys.stderr or open(os.devnull, "w", encoding="utf-8")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="weyear", description="WeYear：用聊天记录生成年度报告")
    ap.add_argument("source", nargs="?", help="聊天记录文件或文件夹（CSV、JSON、JSONL、TXT）；留空则在当前文件夹里找")
    ap.add_argument("--year", type=lambda s: ALL_YEARS if s == "all" else int(s),
                    help="统计年份，或 all 表示全部；默认取数据中最近的一年")
    ap.add_argument("--months", type=_months, default=(1, 12), help="月份范围，如 1-6")
    ap.add_argument("--modules", help="分析角度，用逗号分隔：" + ",".join(MODULES))
    ap.add_argument("--me", help="你在聊天记录里的名字或 ID，通常会自动识别")
    ap.add_argument("--names", choices=("name", "initial"), default="name", help="名字写成原名还是拼音首字母，默认原名")
    ap.add_argument("--cover", choices=("none", "last", "first", "all"), default="none",
                    help="遮住名字的哪一部分：none 不遮，last 遮末位，first 只留首位，all 全部")
    ap.add_argument("--no-groups", action="store_true", help="只统计私聊")
    ap.add_argument("--no-text", action="store_true", help="不读取聊天文字，只统计时间与次数")
    ap.add_argument("--no-model", action="store_true", help="不使用本地语义模型")
    ap.add_argument("--out", type=Path, default=Path("输出"), help="输出文件夹")
    args = ap.parse_args(argv)
    modules = [m.strip() for m in args.modules.split(",")] if args.modules else None
    if modules and (unknown := set(modules) - set(MODULES)):
        ap.error("没有这些分析角度：" + ",".join(sorted(unknown)))
    source = Path(args.source.strip().strip("\"'")) if args.source else None
    try:
        page, stats = generate(source, args.out, year=args.year, months=args.months, modules=modules,
                               groups_too=not args.no_groups, show_names="hidden" if args.cover == "all" else args.names + ("" if args.cover == "none" else "-" + args.cover), me=args.me,
                               read_text=not args.no_text, use_model=not args.no_model)
    except (LoadError, ValueError, OSError) as e:
        print(f"出错了：{e}", file=sys.stderr)
        return 1
    print(f"数据范围：{stats['from']} 至 {stats['to']}\n年报已生成：{page}")
    return 0
