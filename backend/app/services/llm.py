"""LLM 服务：调用百炼 qwen-plus，支持流式生成。

P1 改动：
- 不再每次调用设 dashscope.api_key（启动时统一设一次，消除竞态）。
- 流式生成器内部错误（status!=200 / 非可迭代响应）立即抛，不重试——
  重试流式会重复输出且难以续接。
- 函数保持同步生成器：Starlette StreamingResponse 已用线程池消费，不阻塞事件循环。
"""
from typing import Iterator

from app.config import settings

SYSTEM_PROMPT = (
    "你是一个文档问答助手。请只依据下面提供的参考资料回答用户问题。"
    "如果资料中没有相关信息，请如实说明你不知道，不要编造内容。"
    "回答要简洁、准确，并在适当处引用资料。"
)


def stream_chat(question: str, context: str) -> Iterator[str]:
    """带上下文的流式问答，逐段产出文本。

    Args:
        question: 用户问题
        context:  检索到的资料片段（已拼好的字符串）

    Yields:
        模型生成的增量文本片段
    """
    from app.services.dashscope_client import get_client

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"参考资料：\n{context}\n\n问题：{question}"},
    ]

    responses = get_client().chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        stream=True,
        incremental_output=True,
    )
    for delta in responses.text_stream:
        if delta:
            yield delta
