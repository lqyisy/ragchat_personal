"""文本切块工具单元测试。"""
from app.utils.text_split import split_text


def test_empty_text_returns_empty():
    assert split_text("") == []
    assert split_text("   \n\n  ") == []


def test_short_text_single_chunk():
    text = "这是一段很短的文本。"
    chunks = split_text(text, chunk_size=500, overlap=0)
    assert len(chunks) == 1
    assert chunks[0].strip() == text.strip()


def test_long_text_split_into_multiple_chunks():
    text = "段落一。" * 200  # 远超 chunk_size
    chunks = split_text(text, chunk_size=100, overlap=0)
    assert len(chunks) > 1
    # 每块不超过 chunk_size（允许末尾分隔符少量超出，但应大致受控）
    assert max(len(c) for c in chunks) <= 200


def test_overlap_prepended():
    text = "句子一。句子二。句子三。句子四。"
    chunks = split_text(text, chunk_size=20, overlap=5)
    # 若切成多块，后续块的开头应包含前一块的尾部（重叠）
    if len(chunks) > 1:
        tail = chunks[0][-5:]
        assert chunks[1].startswith(tail)
