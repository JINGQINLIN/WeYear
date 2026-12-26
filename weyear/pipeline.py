"""从数据源到报告文件的完整流程，命令行和窗口应用共用。"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from pathlib import Path

from .analyze import ALL_YEARS, analyze, available_years
from .loader import LoadError, load
from .source import resolve

HERE = Path(__file__).resolve().parent
# 各阶段在总进度里的区间，按大数据量下的实际耗时粗略分配
STAGES = {"read": (.02, .40, "翻阅聊天"), "analyze": (.40, .97, ""), "render": (.97, 1, "装订成册")}
SUFFIX = {"name": "", "name-last": "_遮末位", "name-first": "_只留首位", "initial": "_首字母",
          "initial-last": "_首字母_遮末位", "initial-first": "_首字母_只留首位", "hidden": "_隐藏名字"}
Progress = Callable[[float, str], None]


def render(stats: dict) -> str:
    """把组件、样式和数据合成一个可离线打开的 HTML 文件。"""
    part = lambda name: (HERE / "report" / name).read_text(encoding="utf-8")
    fill = {"YEAR": stats["title"], "STYLE": part("style.css"), "CHARTS": part("charts.js"),
            "POSTERS": part("posters.js"), "VIDEO": part("video.js"),
            "APP": part("app.js"),
            "DATA": json.dumps(stats, ensure_ascii=False).replace("<", "\\u003c")}
    # 只扫描一遍模板，数据里即使出现占位符也不会被再次替换
    return re.sub(r"__(YEAR|STYLE|CHARTS|POSTERS|VIDEO|APP|DATA)__", lambda m: fill[m[1]], part("page.html"))


def _write(path: Path, text: str) -> None:
    """先写到旁边再替换：中途断电也不会留下半个文件，或弄坏上一份年报。"""
    part = path.with_name(path.name + ".part")
    part.write_text(text, encoding="utf-8", errors="replace")
    part.replace(path)


def save(stats: dict, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    base = out / f"WeYear_{stats['title']}{SUFFIX[stats['names']]}"
    page = base.with_suffix(".html")
    try:
        _write(page, render(stats))
        _write(base.with_suffix(".json"), json.dumps(stats, ensure_ascii=False, indent=2))
    except OSError as e:
        raise OSError(f"没能保存到 {out}：{e.strerror or e}。请检查这个文件夹是否可写、磁盘是否已满。") from e
    return page


def generate(source: Path | None, out: Path, *, year: int | None = None, months: tuple[int, int] = (1, 12),
             modules: Iterable[str] | None = None, groups_too: bool = True, show_names: str = "name",
             read_text: bool = True, use_model: bool = True,
             me: str | None = None, progress: Progress = lambda _f, _t: None, log=print) -> tuple[Path, dict]:
    def step(stage: str, f: float, text: str = "") -> None:
        lo, hi, name = STAGES[stage]
        progress(lo + (hi - lo) * min(1, max(0, f)), text or name)

    progress(.01, "准备出发")
    data = resolve(source)
    step("read", 0)
    msgs = load(data, me, lambda f: step("read", f))
    years = available_years(msgs)
    if not years:
        raise LoadError("只有系统消息，没有可统计的内容。")
    log("各年份消息数：" + "，".join(f"{y} 年 {n:,}" for y, n in sorted(years.items())))
    if year not in (None, ALL_YEARS) and year not in years:
        raise LoadError(f"没有 {year} 年的聊天记录，现有：" + "、".join(f"{y} 年" for y in sorted(years)))
    stats = analyze(msgs, max(years) if year is None else year, show_names, modules=modules, months=months, groups_too=groups_too,
                    read_text=read_text, use_model=use_model,
                    progress=lambda f, text: step("analyze", f, text))
    step("render", 0)
    page = save(stats, out)
    progress(1, "完成")
    return page, stats
