"""Desktop shutdown requires both cluster identity and exclusive Vessel ownership."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import Mock, call

import psycopg
import pytest
from click.testing import CliRunner

from lychd.interface.vessel_owner import VESSEL_LOCK_CLASS, VESSEL_LOCK_KEY
from lychd.system import desktop

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("directory", "error"),
    [
        ("other", "does not belong to the dedicated cluster"),
        ("dedicated", "The Vessel is active"),
    ],
)
def test_stop_refuses_unverified_database(
    directory: str, error: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    postgres_root = tmp_path / "postgres"
    monkeypatch.setattr(desktop, "PATH_POSTGRES_ROOT_DIR", postgres_root)
    dedicated = tmp_path / "dedicated"
    dedicated.mkdir()
    (tmp_path / "other").mkdir()
    monkeypatch.setattr(desktop, "_data", lambda: dedicated)
    monkeypatch.setattr(desktop, "require_cluster", Mock())
    monkeypatch.setattr(desktop, "desktop_settings", Mock())
    ctl = Mock(return_value=0)
    monkeypatch.setattr(desktop, "_ctl", ctl)

    connection = Mock()
    connection.execute.return_value.fetchone.side_effect = [(str(tmp_path / directory),), (False,)]
    monkeypatch.setattr(psycopg, "connect", Mock(return_value=connection))

    result = CliRunner().invoke(desktop.stop)

    assert result.exit_code == 1
    assert error in result.output
    assert (postgres_root / ".desktop-management.lock").is_file()
    queries = [call("SHOW data_directory")]
    if directory == "dedicated":
        queries.append(
            call("SELECT pg_try_advisory_lock(%s::integer, %s::integer)", (VESSEL_LOCK_CLASS, VESSEL_LOCK_KEY))
        )
    assert connection.execute.call_args_list == queries
    connection.close.assert_called_once_with()
    ctl.assert_called_once_with("status", check=False)
