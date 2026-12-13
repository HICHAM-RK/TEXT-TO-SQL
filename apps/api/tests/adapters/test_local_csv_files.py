"""Security tests for workspace-scoped local CSV storage."""

from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path

import pytest

from text_to_sql_api.adapters.local_csv_files import LocalCsvFileStore


@pytest.mark.anyio
async def test_store_generates_an_owned_path_and_deletes_only_that_file(tmp_path: Path) -> None:
    content = b"region,revenue\nNorth,1250.00\nSouth,980.50\n"
    store = LocalCsvFileStore(
        root=tmp_path / "uploads",
        max_file_bytes=1024,
        id_factory=lambda: "upload-1",
    )

    stored = await store.save(
        workspace_id="workspace-1",
        submitted_filename="sales.csv",
        content_type="text/csv",
        content_length=len(content),
        content=BytesIO(content),
    )

    assert stored.upload_id == "upload-1"
    assert stored.workspace_id == "workspace-1"
    assert stored.original_name == "sales.csv"
    assert stored.size_bytes == len(content)
    assert stored.sha256_hex == sha256(content).hexdigest()
    assert stored.path == tmp_path / "uploads" / "workspace-1" / "upload-1.csv"
    assert stored.path.read_bytes() == content

    assert await store.delete(workspace_id="workspace-1", upload_id="upload-1") is True
    assert stored.path.exists() is False
    assert await store.delete(workspace_id="workspace-1", upload_id="upload-1") is False


@pytest.mark.anyio
async def test_store_keeps_identical_upload_ids_isolated_by_workspace(tmp_path: Path) -> None:
    store = LocalCsvFileStore(
        root=tmp_path / "uploads",
        max_file_bytes=1024,
        id_factory=lambda: "same-id",
    )
    content = b"value\n1\n"

    first = await store.save(
        workspace_id="workspace-a",
        submitted_filename="first.csv",
        content_type="text/csv",
        content_length=len(content),
        content=BytesIO(content),
    )
    second = await store.save(
        workspace_id="workspace-b",
        submitted_filename="second.csv",
        content_type="text/csv",
        content_length=len(content),
        content=BytesIO(content),
    )

    await store.delete(workspace_id="workspace-a", upload_id="same-id")
    assert first.path.exists() is False
    assert second.path.exists() is True


@pytest.mark.anyio
@pytest.mark.parametrize(
    "submitted_filename, content_type, content, message",
    [
        ("../../sales.csv", "text/csv", b"value\n1\n", "path components"),
        ("nested\\sales.csv", "text/csv", b"value\n1\n", "path components"),
        ("sales.json", "text/csv", b"value\n1\n", "extension"),
        ("sales.csv", "application/json", b"value\n1\n", "content type"),
        ("sales.csv", "text/csv", b"", "empty"),
        ("sales.csv", "text/csv", b"value\n\xff\n", "UTF-8"),
        ("sales.csv", "text/csv", b"value,value\n1,2\n", "unique"),
        ("sales.csv", "text/csv", b"left,right\n1\n", "columns"),
    ],
)
async def test_store_rejects_unsupported_or_malformed_uploads(
    tmp_path: Path,
    submitted_filename: str,
    content_type: str,
    content: bytes,
    message: str,
) -> None:
    root = tmp_path / "uploads"
    store = LocalCsvFileStore(
        root=root,
        max_file_bytes=1024,
        id_factory=lambda: "upload-1",
    )

    with pytest.raises(ValueError, match=message):
        await store.save(
            workspace_id="workspace-1",
            submitted_filename=submitted_filename,
            content_type=content_type,
            content_length=len(content),
            content=BytesIO(content),
        )

    assert tuple(root.rglob("*.*")) == ()


@pytest.mark.anyio
async def test_store_enforces_size_before_and_during_streaming(tmp_path: Path) -> None:
    root = tmp_path / "uploads"
    store = LocalCsvFileStore(
        root=root,
        max_file_bytes=8,
        id_factory=lambda: "upload-1",
    )
    exact_limit = b"value\n1\n"
    oversized = b"value\n123\n"

    stored = await store.save(
        workspace_id="workspace-1",
        submitted_filename="sales.csv",
        content_type="text/csv",
        content_length=len(exact_limit),
        content=BytesIO(exact_limit),
    )
    assert stored.size_bytes == 8
    await store.delete(workspace_id="workspace-1", upload_id="upload-1")

    with pytest.raises(ValueError, match="size limit"):
        await store.save(
            workspace_id="workspace-1",
            submitted_filename="sales.csv",
            content_type="text/csv",
            content_length=len(oversized),
            content=BytesIO(oversized),
        )
    with pytest.raises(ValueError, match="size limit"):
        await store.save(
            workspace_id="workspace-1",
            submitted_filename="sales.csv",
            content_type="text/csv",
            content_length=1,
            content=BytesIO(oversized),
        )

    assert tuple(root.rglob("*.*")) == ()


@pytest.mark.anyio
async def test_store_rejects_workspace_symlink_escape(tmp_path: Path) -> None:
    root = tmp_path / "uploads"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (root / "workspace-1").symlink_to(outside, target_is_directory=True)
    store = LocalCsvFileStore(
        root=root,
        max_file_bytes=1024,
        id_factory=lambda: "upload-1",
    )

    with pytest.raises(ValueError, match="workspace path"):
        await store.save(
            workspace_id="workspace-1",
            submitted_filename="sales.csv",
            content_type="text/csv",
            content_length=8,
            content=BytesIO(b"value\n1\n"),
        )

    assert tuple(outside.iterdir()) == ()


@pytest.mark.parametrize("workspace_id", ["../other", "nested/workspace", "", ".hidden"])
def test_store_rejects_untrusted_workspace_identifiers(
    tmp_path: Path,
    workspace_id: str,
) -> None:
    store = LocalCsvFileStore(root=tmp_path, max_file_bytes=1024)

    with pytest.raises(ValueError, match="workspace identifier"):
        store.path_for(workspace_id=workspace_id, upload_id="upload-1")


@pytest.mark.anyio
async def test_delimited_records_and_configured_row_limit(tmp_path: Path) -> None:
    store = LocalCsvFileStore(root=tmp_path, max_rows=2, max_file_bytes=1024)
    for delimiter in (";", "\t", "|"):
        body = f'a{delimiter}b\n"quoted{delimiter}value"{delimiter}2\n'.encode()
        saved = await store.save(
            workspace_id="w",
            submitted_filename="t.csv",
            content_type="text/csv",
            content_length=None,
            content=BytesIO(body),
        )
        assert saved.path.read_bytes() == body
    for body, message in [(b"a;b\n1;2\n3\n", "record 3"), (b"a\n1\n2\n3\n", "row limit")]:
        with pytest.raises(ValueError, match=message):
            await store.save(
                workspace_id="w",
                submitted_filename="t.csv",
                content_type="text/csv",
                content_length=None,
                content=BytesIO(body),
            )


@pytest.mark.anyio
async def test_utf16_bom_is_normalized_without_dropping_values(tmp_path: Path) -> None:
    text = 'city;currency\nQuébec;"1 200,50 €"\n'
    store = LocalCsvFileStore(root=tmp_path, max_file_bytes=1024)
    saved = await store.save(
        workspace_id="w",
        submitted_filename="t.csv",
        content_type="text/csv",
        content_length=None,
        content=BytesIO(text.encode("utf-16")),
    )
    assert saved.path.read_text() == text
    assert (saved.input_encoding, saved.delimiter, saved.row_count) == ("utf-16", ";", 1)
    assert saved.sha256_hex == sha256(text.encode()).hexdigest()


def test_staged_preview_excludes_sensitive_fields_and_bounds_cells(tmp_path: Path) -> None:
    from text_to_sql_api.application.csv_format import import_sample

    path = tmp_path / "example.csv"
    path.write_text("hidden,title\n" + ("private," + "x" * 170 + "\n") * 7)
    preview = import_sample(path, ",", frozenset({0}))
    assert preview == (("title",),) + (("x" * 160,),) * 5
    with pytest.raises(ValueError, match="no fields available"):
        import_sample(path, ",", frozenset({0, 1}))
