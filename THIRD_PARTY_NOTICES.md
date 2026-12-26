# 第三方资料与许可证

以下是程序使用或随程序分发的组件。

## 桌面窗口与打包

- pywebview（BSD-3-Clause）：https://github.com/r0x0r/pywebview ，用于窗口界面，调用系统自带的 WebView2。它依赖 pythonnet（MIT）、bottle（MIT）、proxy_tools 与 typing_extensions；其中 bottle 的本地服务器在 WeYear 中不会启动。
- PyInstaller（GPL-2.0，附允许分发打包结果的例外条款）：https://github.com/pyinstaller/pyinstaller ，仅用于构建 exe。

## 语义模型与推理

- bge-small-zh-v1.5（MIT，BAAI）：https://huggingface.co/BAAI/bge-small-zh-v1.5 。`weyear/model/bge-small-zh-int8.onnx` 是 https://huggingface.co/Xenova/bge-small-zh-v1.5 提供的 8 位量化 ONNX 版本，未作修改，SHA-256 为 `15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc`。
- multilingual-emotions-small（Apache-2.0，Horizon-Labs）：https://huggingface.co/Horizon-Labs/multilingual-emotions-small ，基于 mmBERT-small（JHU CLSP）。`weyear/model/emotion.onnx` 和 `emotion-tokens.json` 是修改后的版本：裁剪了词表，权重改为 8 位，步骤见 `tools/make_emotion_model.py`。许可证全文在 `weyear/model/LICENSE-Apache-2.0.txt`。
- tokenizers（Apache-2.0，Hugging Face）：https://github.com/huggingface/tokenizers
- pypinyin（MIT）：https://github.com/mozillazg/python-pinyin ，用于名字的拼音首字母。
- ONNX Runtime（MIT，Microsoft）：https://github.com/microsoft/onnxruntime
- NumPy（BSD-3-Clause）：https://github.com/numpy/numpy
- jieba（MIT）：https://github.com/fxsjy/jieba ，中文分词与词典。
