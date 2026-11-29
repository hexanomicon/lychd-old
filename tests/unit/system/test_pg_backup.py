"""Exclusive publication of the physical backup receipt."""

# pyright: reportPrivateUsage=false

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from lychd.system import pg_backup

if TYPE_CHECKING:
    from pathlib import Path
    from typing import TextIO


def test_partial_receipt_is_never_published(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_write(_record: object, stream: TextIO) -> None:
        stream.write("{")
        msg = "write failed"
        raise OSError(msg)

    monkeypatch.setattr(pg_backup.json, "dump", fail_write)
    with pytest.raises(OSError, match="write failed"):
        pg_backup._publish_receipt(tmp_path, "123")
    assert list(tmp_path.iterdir()) == []


def test_existing_receipt_is_preserved(tmp_path: Path) -> None:
    receipt = tmp_path / "verified.json"
    receipt.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        pg_backup._publish_receipt(tmp_path, "123")
    assert receipt.read_bytes() == b"existing"
    assert list(tmp_path.iterdir()) == [receipt]
