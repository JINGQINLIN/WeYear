"""把开源的多语言情绪模型裁成中文聊天够用的大小，输出到 weyear/model/emotion.onnx 和 emotion-tokens.json。

模型：Horizon-Labs/multilingual-emotions-small（Apache-2.0，基于 mmBERT-small）
https://huggingface.co/Horizon-Labs/multilingual-emotions-small

原版支持三十多种语言，词表 25.6 万，占了大半体积。这里只留汉字、短的拉丁字母串、标点和表情，
保留下来的词编码方式不变；再把其余权重量化成 8 位。

用法：python tools/make_emotion_model.py 模型文件夹（含 onnx 的 model_quantized.onnx 和 tokenizer.json）
需要：pip install onnx onnx-ir onnxruntime
"""
import json
import re
import sys
from pathlib import Path

import onnx
from onnx import numpy_helper
from onnxruntime.quantization.matmul_nbits_quantizer import MatMulNBitsQuantizer

source, out = Path(sys.argv[1]), Path(__file__).resolve().parent.parent / "weyear" / "model"
KEEP = re.compile("[▁\\s\u0021-\u007e\u2010-\u203b\u2600-\u27bf\u3000-\u303f\u3400-\u9fff\uff01-\uffee\ufe0f\u200d\U0001f000-\U0001faff]+")

spec = json.loads((source / "tokenizer.json").read_text(encoding="utf-8"))
vocab, special = spec["model"]["vocab"], {t["content"] for t in spec["added_tokens"]}


def wanted(token: str) -> bool:
    if re.fullmatch("<0x[0-9A-F]{2}>", token) or token in ("<pad>", "<eos>", "<bos>", "<unk>", "<mask>"):
        return True
    if token in special or not KEEP.fullmatch(token):
        return False
    # 拼出一个词的各段都比它短，所以按长度截断不会打断词与词之间的合并关系
    return len(token) <= (3 if re.search("[A-Za-z]", token) else 4)


kept = sorted((t for t in vocab if wanted(t)), key=vocab.get)
renumber = {t: i for i, t in enumerate(kept)}
spec["model"]["vocab"] = renumber
spec["model"]["merges"] = [m for m in spec["model"]["merges"] if m[0] in renumber and m[1] in renumber and m[0] + m[1] in renumber]
spec["added_tokens"] = [{**t, "id": renumber[t["content"]]} for t in spec["added_tokens"] if t["content"] in renumber]
text = json.dumps(spec["post_processor"], ensure_ascii=False)
for t in ("<bos>", "<eos>"):
    text = text.replace(f'"ids": [{vocab[t]}]', f'"ids": [{renumber[t]}]').replace(f'["{t}", {vocab[t]}]', f'["{t}", {renumber[t]}]')
spec["post_processor"] = json.loads(text)
(out / "emotion-tokens.json").write_text(json.dumps(spec, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

model = onnx.load(source / "model_quantized.onnx")
rows = [vocab[t] for t in kept]
for item in model.graph.initializer:
    if list(item.dims)[:1] == [len(vocab)]:
        item.CopyFrom(numpy_helper.from_array(numpy_helper.to_array(item)[rows], item.name))
# 只量化权重、每 32 个数一组：整体的动态量化会让“气死我了”这类短句的分数明显漂移
quantizer = MatMulNBitsQuantizer(model, bits=8, block_size=32, is_symmetric=True)
quantizer.process()
quantizer.model.save_model_to_file(str(out / "emotion.onnx"))
print(f"词表 {len(vocab):,} → {len(kept):,}，模型 {(out / 'emotion.onnx').stat().st_size / 1e6:.0f} MB")
