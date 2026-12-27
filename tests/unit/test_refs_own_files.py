"""Why an own file cannot be shown: it may not be read, or it is not there."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from archiwista.errors import PreviewUnavailableError
from archiwista.refs import FileRef, ObjectResolver


@pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0, reason="root reads every folder"
)
def test_a_folder_that_may_not_be_read_is_no_missing_file(tmp_path: Path) -> None:
    """The person is told to look at the rights, not for the file."""
    closed = tmp_path / "sub"
    closed.mkdir()
    (closed / "a.tif").write_bytes(b"x")
    detail = SimpleNamespace(
        file=SimpleNamespace(state="present", path="sub/a.tif"),
        folder=SimpleNamespace(path=str(tmp_path)),
        disk_path="sub/a.tif",
        stamp=None,
    )
    resolver = ObjectResolver.__new__(ObjectResolver)
    closed.chmod(0)
    try:
        with pytest.raises(PreviewUnavailableError) as refused:
            resolver._working(FileRef("raba", "sub/a.tif"), detail)  # type: ignore[arg-type]
    finally:
        closed.chmod(0o755)

    assert refused.value.reason == "unreadable"
