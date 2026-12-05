"""文档管理路由：上传、列表、删除。

P0：所有接口需登录（Depends(get_current_user)）；上传加大小上限与真实类型校验。
"""
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.core.deps import get_current_user
from app.core.logging import get_logger
from app.core.rate_limit import get_user_key, limiter
from app.models.user import User
from app.schemas.document import DeleteResponse, DocumentInfo, UploadResponse
from app.services import embedding, elasticsearch_store, milvus_store
from app.utils.text_split import split_text

router = APIRouter(prefix="/api/documents", tags=["documents"])
logger = get_logger(__name__)

# 支持的文件类型 → 解析方式
SUPPORTED_EXT = {".txt", ".md", ".markdown", ".pdf"}

# PDF 魔数（%PDF-）
_PDF_MAGIC = b"%PDF-"
_MAX_BYTES = settings.upload_max_size_mb * 1024 * 1024


def _extract_text(filename: str, content: bytes) -> str:
    """根据扩展名解析文件内容为纯文本。"""
    name = filename.lower()
    if name.endswith(".pdf"):
        try:
            from io import BytesIO

            from pypdf import PdfReader
        except ImportError:
            raise HTTPException(500, "pypdf 未安装，无法解析 PDF")
        reader = PdfReader(BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    else:
        # txt / md：直接解码
        return content.decode("utf-8", errors="ignore")


async def _read_limited(file: UploadFile) -> bytes:
    """流式读取上传文件，超过大小上限立即拒绝，避免大文件打满内存。"""
    buf = bytearray()
    while chunk := await file.read(1024 * 1024):  # 每次读 1MB
        buf.extend(chunk)
        if len(buf) > _MAX_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"文件过大，上限 {settings.upload_max_size_mb}MB",
            )
    return bytes(buf)


def _validate_real_type(filename: str, content: bytes) -> None:
    """按 magic number 校验真实文件类型，防止改扩展名绕过。"""
    name = filename.lower()
    if name.endswith(".pdf"):
        if not content.startswith(_PDF_MAGIC):
            raise HTTPException(400, "文件不是有效的 PDF")
    else:
        # txt / md：尝试解码为文本，含大量不可打印字符则视为二进制伪造
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(400, "文件不是有效的文本文件")


@router.post("/upload", response_model=UploadResponse)
@limiter.limit(f"{settings.rate_limit_per_minute}/minute", key_func=get_user_key)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """上传文档：解析 → 切块 → 向量化 → 入库。"""
    filename = file.filename or "upload.txt"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED_EXT:
        raise HTTPException(400, f"不支持的文件类型 {ext}，仅支持 {SUPPORTED_EXT}")

    content = await _read_limited(file)
    _validate_real_type(filename, content)
    text = _extract_text(filename, content)
    if not text.strip():
        raise HTTPException(400, "文件内容为空或无法解析")

    chunks = split_text(text)
    if not chunks:
        raise HTTPException(400, "切分后无有效内容")

    # 同步阻塞调用（embedding 调 DashScope、insert 调 Milvus）放入线程池，
    # 避免阻塞事件循环（其它请求仍可并发响应）。
    vectors = await run_in_threadpool(embedding.embed, chunks)
    if len(vectors) != len(chunks):
        raise HTTPException(500, "向量化数量与分块不一致")

    doc_id = await run_in_threadpool(milvus_store.insert, chunks, vectors, filename)
    try:
        await run_in_threadpool(elasticsearch_store.index_chunks, doc_id, chunks, filename)
    except Exception as exc:
        try:
            await run_in_threadpool(milvus_store.delete_doc, doc_id)
        except Exception:
            logger.exception("ES 双写失败后的 Milvus 回滚失败", extra={"doc_id": doc_id})
        raise HTTPException(503, "关键词索引暂时不可用，请稍后重试") from exc
    return UploadResponse(doc_id=doc_id, source=filename, chunks=len(chunks))


@router.get("", response_model=list[DocumentInfo])
async def list_documents(current_user: User = Depends(get_current_user)):
    """列出所有已入库文档。"""
    return milvus_store.list_docs()


@router.delete("/{doc_id}", response_model=DeleteResponse)
async def delete_document(
    doc_id: str,
    current_user: User = Depends(get_current_user),
):
    """删除某文档及其所有分块。"""
    # 文档操作做所有权校验需要元数据库，P3 再做；P0 仅校验 doc_id 格式防注入。
    try:
        deleted = milvus_store.delete_doc(doc_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="非法的文档 ID 格式")
    try:
        await run_in_threadpool(elasticsearch_store.delete_doc, doc_id)
    except Exception as exc:
        raise HTTPException(503, "关键词索引删除失败，请稍后重试") from exc
    return DeleteResponse(doc_id=doc_id, deleted=deleted > 0)
