"""文档接口集成测试：上传加固、列表、删除（mock embedding + milvus）。"""


def _make_text_file(content: str, filename: str = "a.txt"):
    import io
    return io.BytesIO(content.encode("utf-8")), filename


def test_upload_success(auth_client, mock_milvus, mock_elasticsearch):
    content = "这是一段测试文本，用于验证上传流程。\n\n第二段落内容。"
    f, name = _make_text_file(content)
    r = auth_client.post(
        "/api/documents/upload",
        files={"file": (name, f, "text/plain")},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["source"] == name
    assert data["chunks"] >= 1
    assert len(data["doc_id"]) == 16
    assert len(mock_elasticsearch["indexed"]) == 1


def test_upload_oversize_rejected(auth_client, mock_milvus, monkeypatch):
    # 把上限改到 1MB，造一个超限文件
    from app.routers import documents
    monkeypatch.setattr(documents, "_MAX_BYTES", 1024 * 1024)
    big = b"x" * (2 * 1024 * 1024)
    import io
    r = auth_client.post(
        "/api/documents/upload",
        files={"file": ("big.txt", io.BytesIO(big), "text/plain")},
    )
    assert r.status_code == 413


def test_upload_fake_pdf_rejected(auth_client, mock_milvus):
    # 扩展名是 pdf 但内容不是 PDF（无 %PDF- 魔数）
    import io
    r = auth_client.post(
        "/api/documents/upload",
        files={"file": ("fake.pdf", io.BytesIO(b"not a pdf content"), "application/pdf")},
    )
    assert r.status_code == 400


def test_upload_unsupported_ext(auth_client, mock_milvus):
    import io
    r = auth_client.post(
        "/api/documents/upload",
        files={"file": ("a.exe", io.BytesIO(b"binary"), "application/octet-stream")},
    )
    assert r.status_code == 400


def test_list_documents(auth_client, mock_milvus):
    r = auth_client.get("/api/documents")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_delete_invalid_doc_id(auth_client, mock_milvus):
    r = auth_client.delete("/api/documents/!!!invalid")
    assert r.status_code == 400


def test_delete_valid_doc_id(auth_client, mock_milvus, mock_elasticsearch):
    r = auth_client.delete("/api/documents/0123456789abcdef")
    assert r.status_code == 200
    assert r.json()["deleted"] is True
    assert mock_elasticsearch["deleted"] == ["0123456789abcdef"]


def test_chat_stream(auth_client, mock_milvus):
    r = auth_client.post("/api/chat", json={"question": "测试问题"})
    assert r.status_code == 200
    assert "text/event-stream" in r.headers.get("content-type", "")
    body = r.text
    assert "data:" in body
    assert "[DONE]" in body
    # P2a: 应含 sources 事件
    assert '"sources"' in body
    assert "a.txt" in body  # mock_milvus 返回的来源文件名
