"""文本切块工具：递归字符切分，带重叠。

思路参考 LangChain 的 RecursiveCharacterTextSplitter，但这里手写一份，
避免引入重型依赖。切分顺序：先按段落，再按句子，最后按字符。
"""
from typing import List

from app.config import settings

# 切分优先级：段落 > 换行 > 句号 > 字符
_SEPARATORS = ["\n\n", "\n", "。", "！", "？", ".", "!", "?", " "]


def _split_one(text: str, separator: str) -> List[str]:
    """按单个分隔符切，保留分隔符在块尾。"""
    if separator == "":
        return list(text)
    parts = text.split(separator)
    return [p + separator for p in parts[:-1]] + [parts[-1]]


def _recursive_split(text: str, separators: List[str], chunk_size: int) -> List[str]:
    """递归切分到不超过 chunk_size。"""
    if len(text) <= chunk_size:
        return [text] if text.strip() else []

    sep = separators[0]
    rest = separators[1:]
    pieces = _split_one(text, sep) if sep else list(text)

    # 如果当前分隔符切完每块都还太长，用更细的分隔符
    if any(len(p) > chunk_size for p in pieces) and rest:
        return _recursive_split(text, rest, chunk_size)

    # 合并相邻小块到 chunk_size 以内
    result: List[str] = []
    buf = ""
    for p in pieces:
        if len(buf) + len(p) <= chunk_size:
            buf += p
        else:
            if buf.strip():
                result.append(buf)
            # 单块本身就超长且没有更细分隔符时，硬切
            if len(p) > chunk_size and not rest:
                for i in range(0, len(p), chunk_size):
                    result.append(p[i : i + chunk_size])
                buf = ""
            else:
                buf = p
    if buf.strip():
        result.append(buf)
    return result


def split_text(text: str, chunk_size: int = None, overlap: int = None) -> List[str]:
    """把长文本切成带重叠的块。

    Args:
        text: 原文
        chunk_size: 每块最大字符数，默认取配置
        overlap: 相邻块重叠字符数，默认取配置

    Returns:
        切分后的文本块列表
    """
    chunk_size = chunk_size or settings.chunk_size
    overlap = overlap or settings.chunk_overlap

    text = text.strip()
    if not text:
        return []

    raw = _recursive_split(text, _SEPARATORS, chunk_size)
    if len(raw) <= 1:
        return raw

    # 加重叠：每个块末尾 overlap 个字符拼到下一块开头
    chunks: List[str] = [raw[0]]
    for prev, cur in zip(raw, raw[1:]):
        head = prev[-overlap:] if overlap < len(prev) else ""
        chunks.append(head + cur)
    return [c for c in chunks if c.strip()]
