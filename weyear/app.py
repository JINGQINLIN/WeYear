"""窗口应用：引导、选择、实时进度，然后在大窗口里翻开年报。"""
from __future__ import annotations

import ctypes
import json
import os
import tempfile
import threading
import traceback
from datetime import date, datetime
from pathlib import Path

from . import __version__, semantic
from .analyze import ALL_YEARS, MODULES, MODEL_MODULES, TEXT_MODULES
from .loader import LoadError, NeedMe
from .pipeline import HERE, generate, save
from .source import beside, find_source

WINE = "#430a1d"


def output_folder() -> Path:
    documents = Path.home() / "Documents"
    return (documents if documents.is_dir() else Path.home()) / "WeYear"


class Cancelled(Exception):
    """用户关掉了窗口，生成随之停止。"""


def _handle(window) -> int:
    return window.native.Handle.ToInt64()


def _place(window, size: tuple[int, int] | None) -> None:
    """摆放无边框窗口。size 为逻辑像素时居中，为 None 时铺满所在屏幕。

    无边框窗口交给系统最大化会错位、尺寸也会被扣掉边框，因此按显示器和缩放比例自行计算。"""
    try:
        from ctypes import wintypes
        user, hwnd = ctypes.windll.user32, wintypes.HWND(_handle(window))
        corner = ctypes.c_int(2 if size else 1)  # Windows 11：居中时圆角带投影，铺满时直角
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), 4)

        class Info(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("full", wintypes.RECT), ("work", wintypes.RECT),
                        ("flags", wintypes.DWORD)]
        info = Info(size=ctypes.sizeof(Info))
        user.MonitorFromWindow.restype = wintypes.HMONITOR
        user.GetMonitorInfoW(wintypes.HMONITOR(user.MonitorFromWindow(hwnd, 1)), ctypes.byref(info))
        area = info.work if size else info.full
        left, top, wide, high = area.left, area.top, area.right - area.left, area.bottom - area.top
        if size:
            scale = user.GetDpiForWindow(hwnd) / 96
            w, h = min(wide, round(size[0] * scale)), min(high, round(size[1] * scale))
            left, top, wide, high = left + (wide - w) // 2, top + (high - h) // 2, w, h
        user.SetWindowPos(hwnd, None, left, top, wide, high, 0x0004 | 0x0010)  # 不改层级与焦点
    except (OSError, AttributeError):
        pass  # 只影响观感，失败时照常使用


def _raise(window) -> None:
    """把窗口提到最前。生成要等一会儿，用户可能已经切去别的程序，系统不允许后台窗口直接抢到前面。"""
    try:
        from ctypes import wintypes
        user, hwnd = ctypes.windll.user32, wintypes.HWND(_handle(window))
        for layer in (-1, -2):  # 先置顶、随即取消：停在最上面，但不会一直压着别的窗口
            user.SetWindowPos(hwnd, wintypes.HWND(layer), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
        user.SetForegroundWindow(hwnd)
    except (OSError, AttributeError):
        pass


def _appear(window, size: tuple[int, int] | None, script: str = "") -> None:
    """页面就绪、位置摆好之后再显示，避免白屏和跳动。"""
    def ready() -> None:
        _place(window, size)
        window.show()
        _place(window, size)  # 首次显示时框架可能重设位置
        _raise(window)
        if script:
            window.evaluate_js(script)
    window.events.loaded += ready


def _write_log(error: Exception) -> str:
    """只记录出错的代码位置，不写错误内容，避免带出聊天文字。"""
    try:
        path = output_folder() / "错误记录.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        where = "\n".join(f"  {Path(f.filename).name}:{f.lineno} {f.name}" for f in traceback.extract_tb(error.__traceback__))
        path.write_text(f"WeYear {__version__}  {datetime.now():%Y-%m-%d %H:%M}\n{type(error).__name__}\n{where}\n", encoding="utf-8")
        return f"\n反馈时请附上：{path}\n里面只有代码位置，没有聊天内容。"
    except OSError:
        return ""


def _has_webview2() -> bool:
    """界面依赖系统的 WebView2（Windows 11 自带，少数 Windows 10 没有）。"""
    import winreg
    key = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for root, base in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node"), (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE"),
                       (winreg.HKEY_CURRENT_USER, "Software")):
        try:
            with winreg.OpenKey(root, base + "\\" + key) as k:
                if winreg.QueryValueEx(k, "pv")[0] not in ("", "0.0.0.0"):
                    return True
        except OSError:
            continue
    return False


class ReportApi:
    """年报窗口的页面内按钮：最小化、还原 / 铺满、关闭。"""

    def __init__(self, size: tuple[int, int], full: bool):
        self._window = None
        self._size, self._full = size, full

    def minimize(self) -> None:
        self._window.minimize()

    def toggle(self) -> bool:
        self._full = not self._full
        _place(self._window, None if self._full else self._size)
        return self._full

    def close(self) -> None:
        self._window.destroy()


def settings_file() -> Path:
    return output_folder() / "settings.json"


class Api:
    """暴露给引导页的方法。下划线开头的成员不会暴露。"""

    def __init__(self, source: Path | None = None):
        self._window = None
        self._worker: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._job = {"state": "idle", "value": 0.0, "text": "", "error": ""}
        self._page: Path | None = None
        self._sources: dict[str, Path] = {}
        self._given = source
        self._grants = self._load_grants()

    @staticmethod
    def _load_grants() -> dict | None:
        """用户上次的授权；没有保存过返回 None，引导页会先询问。"""
        try:
            saved = json.loads(settings_file().read_text(encoding="utf-8"))["grants"]
            return {"text": saved["text"] is True, "model": saved["text"] is True and saved["model"] is True}
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def grant(self, text: bool, model: bool) -> dict:
        """保存授权。语义模型要读文字，所以以文字授权为前提。"""
        self._grants = {"text": bool(text), "model": bool(text and model)}
        settings_file().parent.mkdir(parents=True, exist_ok=True)
        settings_file().write_text(json.dumps({"grants": self._grants}), encoding="utf-8")
        return self._grants

    def init(self) -> dict:
        return {"source": self.scan(), "allYears": ALL_YEARS,
                "year": date.today().year, "modules": list(MODULES),
                "needText": sorted(TEXT_MODULES), "needModel": sorted(MODEL_MODULES),
                "grants": self._grants, "modelReady": semantic.available()}

    def scan(self) -> str:
        """拖到程序图标上的文件优先；否则在程序所在的文件夹里找。没找到返回空字符串。"""
        found = self._given or find_source(beside())
        return self._remember(found) if found else ""

    def template(self) -> None:
        """把 CSV 模板放到输出文件夹并打开，照着填就能用。"""
        path = output_folder() / "聊天记录模板.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text((HERE / "template.csv").read_text(encoding="utf-8"), encoding="utf-8-sig")
        os.startfile(path.parent)

    def _remember(self, path: Path) -> str:
        key = str(len(self._sources))
        self._sources[key] = path
        return key

    def pick(self, kind: str) -> str | None:
        """自动找不到时，手动选择文件夹或导出文件。"""
        import webview
        if kind == "file":
            chosen = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=("聊天记录 (*.csv;*.json;*.jsonl;*.txt)",))
        else:
            chosen = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        if not chosen:
            return None
        path = Path(chosen[0] if isinstance(chosen, (tuple, list)) else chosen)
        return self._remember(path)

    def start(self, options: dict) -> bool:
        with self._lock:
            if self._job["state"] == "running":
                return False
            self._job = {"state": "running", "value": 0.0, "text": "准备出发", "error": ""}
        self._worker = threading.Thread(target=self._run, args=(options,), daemon=True)
        self._worker.start()
        return True

    def _run(self, o: dict) -> None:
        def progress(value: float, text: str) -> None:
            if self._stop.is_set():
                raise Cancelled
            self._job.update(value=max(self._job["value"], value), text=text)
        try:
            months = sorted(min(12, max(1, int(m))) for m in o["months"])
            source = self._sources.get(str(o.get("source")))
            if source is None:
                raise LoadError("没有找到聊天记录，请先选择文件夹或文件。")
            grants = self._grants or {"text": False, "model": False}  # 没有明确同意，就不读内容
            self._page, _ = generate(
                source, output_folder(), year=int(o["year"]), months=(months[0], months[-1]),
                modules=[m for m in o["modules"] if m in MODULES], groups_too=bool(o["groups"]),
                show_names=str(o["names"]), read_text=grants["text"], use_model=grants["model"], me=o.get("me") or None,
                progress=progress, log=lambda _text: None)
            self._job.update(state="done", value=1.0)
        except NeedMe as e:  # 让使用者点选自己，再继续
            self._job.update(state="who", names=e.names)
        except (LoadError, ValueError, OSError) as e:
            self._job.update(state="error", error=str(e))
        except Cancelled:
            self._job.update(state="idle")
        except Exception as e:  # 未预料的错误也要让界面有反馈，而不是停在半路
            note = _write_log(e)
            self._job.update(state="error", error=f"出现了没有预料到的问题（{type(e).__name__}）。{note}")

    def _shutdown(self) -> None:
        """等生成线程停下再退出，避免留下写了一半的文件。"""
        self._stop.set()
        if self._worker and self._worker.is_alive():
            self._worker.join(60)

    def progress(self) -> dict:
        return dict(self._job)

    def demo(self) -> None:
        stats = json.loads((HERE / "demo.json").read_text(encoding="utf-8"))
        self._page = save(stats, Path(tempfile.gettempdir()) / "WeYear 示例")
        self.open_report()

    def open_report(self) -> None:
        self._open((1360, 860), True)

    def _open(self, size: tuple[int, int], full: bool) -> None:
        import webview
        if not self._page:
            return
        api = ReportApi(size, full)
        api._window = webview.create_window("WeYear", self._page.as_uri(), js_api=api, width=size[0], height=size[1],
                                            frameless=True, easy_drag=False, background_color=WINE, hidden=True)
        _appear(api._window, None if full else size)

    def open_phone(self) -> None:
        """用手机大小的窗口预览。"""
        self._open((412, 860), False)

    def open_folder(self) -> None:
        if self._page:
            os.startfile(self._page.parent)

    def minimize(self) -> None:
        self._window.minimize()

    def close(self) -> None:
        self._window.destroy()


def main(argv: list[str]) -> int:
    if not _has_webview2():
        ctypes.windll.user32.MessageBoxW(None, "WeYear 的界面需要微软的 WebView2 运行时，这台电脑上没有找到。\n\n"
                                         "请在微软官网搜索“WebView2 运行时”，安装常青版后再打开。", "WeYear", 0x40)
        return 1
    # 允许年报的背景音乐自动响起（页面右上角可以静音）
    os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--autoplay-policy=no-user-gesture-required")
    import webview
    api = Api(Path(argv[0]).resolve() if argv and Path(argv[0]).exists() else None)
    webview.settings["ALLOW_DOWNLOADS"] = True  # 报告里的“保存画报”会弹出系统保存窗口
    api._window = webview.create_window(
        "WeYear", html=(HERE / "ui" / "launcher.html").read_text(encoding="utf-8"), js_api=api,
        width=980, height=660, resizable=False, frameless=True, easy_drag=False, background_color=WINE,
        hidden=True)
    _appear(api._window, (980, 660), "intro()")
    webview.start(gui="edgechromium")
    api._shutdown()
    return 0
