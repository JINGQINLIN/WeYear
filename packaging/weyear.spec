# 用法：python -m PyInstaller packaging/weyear.spec --noconfirm
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).parent
PKG = ROOT / "weyear"
datas = [(str(p), str(p.parent.relative_to(ROOT))) for d in ("report", "ui", "model") for p in (PKG / d).iterdir() if p.is_file()]
datas += [(str(PKG / name), "weyear") for name in ("demo.json", "template.csv")]
datas += collect_data_files("pypinyin", includes=["*.json"])
datas += [(str(ROOT / name), ".") for name in ("LICENSE", "THIRD_PARTY_NOTICES.md")]

a = Analysis([str(PKG / "__main__.py")], pathex=[str(ROOT)], datas=datas,
             hiddenimports=["weyear.app", "weyear.cli", "onnxruntime", "numpy", "jieba", "jieba.posseg", "tokenizers"], excludes=["tkinter", "cryptography", "PIL", "onnx", "sympy"])
# jieba 的神经网络词典和 TF-IDF 词表用不到，占 12 MB
a.datas = [d for d in a.datas if "lac_small" not in d[0] and not d[0].startswith(("jieba\\analyse", "jieba/analyse"))]
exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, [], name="WeYear", console=False, upx=False,
          icon=str(ROOT / "assets" / "weyear.ico"))
