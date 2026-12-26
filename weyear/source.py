"""找到要统计的聊天记录。把文件放在程序旁边，这里会自动找到。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from .loader import LoadError, is_export

SKIP = {"node_modules", "__pycache__", "venv", "site-packages", "WeYear"}
DEPTH, FOLDERS, FILES = 4, 3000, 20000    # 程序可能被放在“下载”这类很大的文件夹里，只看浅层


def beside() -> Path:
    """程序所在的文件夹；从源码运行时是当前文件夹。"""
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path.cwd()


def find_source(root: Path) -> Path | None:
    """在文件夹里找聊天记录。有好几份时取最近更新的一份。"""
    found: dict[Path, float] = {}
    level, folders, files = [root], 0, 0
    for _ in range(DEPTH + 1):
        deeper = []
        for folder in level:
            folders += 1
            try:
                entries = list(os.scandir(folder))
            except OSError:
                continue
            for e in entries:
                if e.is_dir():
                    if not e.name.startswith((".", "$")) and e.name not in SKIP:
                        deeper.append(Path(e.path))
                    continue
                files += 1
                path = Path(e.path)
                if is_export(path):
                    # 同一份导出常分成很多文件，按第一层文件夹归到一起
                    top = root / path.relative_to(root).parts[0] if folder != root else root
                    found[top] = max(found.get(top, 0), e.stat().st_mtime)
            if folders > FOLDERS or files > FILES:
                deeper = []
                break
        level = deeper
    return max(found, key=found.get) if found else None


def resolve(source: Path | None) -> Path:
    """使用者指定的位置，或程序旁边自动找到的文件。"""
    if source is not None:
        source = source.expanduser().resolve()
        if not source.exists():
            raise LoadError(f"找不到：{source}")
        return source
    found = find_source(beside())
    if found is None:
        raise LoadError("没有找到聊天记录。请把 CSV、JSON 或 TXT 文件放到程序所在的文件夹。")
    return found
