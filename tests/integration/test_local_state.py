"""The move of Archiwista 0.8's local state and caches out of the data folder.

A former layout is made by Archiwista itself with paths whose homes are the
data folder (as 0.8 kept them): an index with a finished job and a one-time
token, the job's log, the lock of an ended supervisor, a process's scratch,
the preview cache with its accounting database and ``.incoming/``, and a
producer's cache. The first command other than ``archiwista doctor`` under
0.9's paths moves them (A-ADR-067).
"""

import errno
import json
import os
import shutil
import sqlite3
import threading
import time
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from archiwista import local_state
from archiwista.auth import LOCAL_OWNER
from archiwista.cli import main
from archiwista.config import AppPaths, AppSettings, ConfigStore, SettingsService
from archiwista.jobs import JobSupervisor
from archiwista.previews.cache import CACHE_FILE, INCOMING_DIR, PreviewCache
from archiwista.security import issue_one_time_token, redeem_one_time_token
from archiwista.state import StateStore
from archiwista.state.backup import copy_name
from tests.fixtures.cli_errors import refusal
from tests.fixtures.local_server import NoSources
from tests.fixtures.perf_server import serve_paths, serve_process
from tests.fixtures.server_logs import records

JOB_TIMEOUT_S = 120.0
# The owner lock of a supervisor that ended long ago: nobody holds it.
ENDED_OWNER = "owner-4194304.lock"
OBJECT = Path("objects") / "ab" / ("ab" * 32) / "raster-r1" / "info.json"
INCOMING = Path(INCOMING_DIR) / "host_1_token" / "part.png"
PRODUCER_CACHE = Path("kartograf") / "metadata.db"


@dataclass(frozen=True)
class Former:
    """A layout of Archiwista 0.8 and where 0.9 keeps the same files."""

    old: AppPaths
    new: AppPaths
    token: str
    job_id: str


@pytest.fixture
def former(tmp_path: Path) -> Former:
    """Make the layout of 0.8: everything in the data folder."""
    old = AppPaths(
        config_file=tmp_path / "config" / "config.toml", data_dir=tmp_path / "data"
    )
    new = AppPaths(
        config_file=old.config_file,
        data_dir=old.data_dir,
        cache_home=tmp_path / "cache" / "nogat" / "archiwista",
        state_home=tmp_path / "state" / "nogat" / "archiwista",
        backup_home=tmp_path / "nogat-data" / "backup" / "archiwista",
    )
    ConfigStore(old.config_file).save(AppSettings())
    settings = SettingsService(ConfigStore(old.config_file), NoSources())
    with JobSupervisor(old, settings) as jobs:
        job = jobs.submit("own_scan", actor=LOCAL_OWNER)
        assert jobs.wait(job.id, JOB_TIMEOUT_S).state == "succeeded"
    token = issue_one_time_token(old.index_file, "agent", minted_by=LOCAL_OWNER)
    StateStore(old.state_file).add_user("anna", name="Anna", actor=LOCAL_OWNER)
    (old.jobs_dir / ENDED_OWNER).write_bytes(b"")
    (old.jobs_dir / f"{job.id}.cancel").write_bytes(b"")
    scratch = old.work_dir / "host_7_dead" / "copy.gpkg"
    scratch.parent.mkdir(parents=True)
    scratch.write_bytes(b"x" * 64)
    PreviewCache(old.previews_dir, limit_bytes=1024**3).close()
    for name, data in ((OBJECT, b"{}"), (INCOMING, b"p")):
        (old.previews_dir / name).parent.mkdir(parents=True, exist_ok=True)
        (old.previews_dir / name).write_bytes(data)
    (old.cache_dir / PRODUCER_CACHE).parent.mkdir(parents=True)
    (old.cache_dir / PRODUCER_CACHE).write_bytes(b"m" * 128)
    (old.areas_dir / "a1").mkdir(parents=True)
    (old.areas_dir / "a1" / "area.geojson").write_text("{}", encoding="utf-8")
    return Former(old, new, token.token, job.id)


def jobs_listed(capsys: pytest.CaptureFixture[str], paths: AppPaths) -> list[str]:
    """Run ``archiwista jobs list --json`` under ``paths``; return the job ids."""
    status = main(["jobs", "list", "--json"], registry=NoSources(), paths=paths)
    out, err = capsys.readouterr()
    assert status == 0, err
    assert err == ""
    return [item["id"] for item in json.loads(out)["items"]]


def across_file_systems(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let every rename between two directories fail as across file systems."""
    rename = local_state._rename

    def refused(source: Path, target: Path) -> None:
        if Path(source).parent != Path(target).parent:
            raise OSError(errno.EXDEV, os.strerror(errno.EXDEV), str(source))
        rename(source, target)

    monkeypatch.setattr(local_state, "_rename", refused)


def assert_moved(former: Former) -> None:
    """Every former entry is in its new place, the data's own files stay."""
    old, new = former.old, former.new
    for entry in ("index.sqlite", "jobs", "work", "previews", "cache"):
        assert not (old.data_dir / entry).exists(), entry
    assert not list(old.data_dir.glob("index.sqlite*"))
    assert (old.state_file.is_file(), old.areas_dir.is_dir()) == (True, True)
    assert (new.jobs_dir / f"{former.job_id}.log").is_file()
    assert not list(new.jobs_dir.glob("owner-*.lock"))
    assert not new.work_dir.exists()
    assert (new.previews_dir / CACHE_FILE).is_file()
    assert (new.previews_dir / OBJECT).read_bytes() == b"{}"
    assert not (new.previews_dir / INCOMING_DIR).exists()
    assert (new.cache_dir / PRODUCER_CACHE).read_bytes() == b"m" * 128
    assert not list(new.local_state.glob("*.partial"))
    assert not list(new.previews_dir.glob("*.partial"))
    granted = redeem_one_time_token(new.index_file, former.token)
    assert granted is not None
    assert granted.principal_id == LOCAL_OWNER.id
    supervisor = JobSupervisor(
        new, SettingsService(ConfigStore(new.config_file), NoSources())
    )
    with supervisor as jobs:
        assert jobs.log(former.job_id) is not None


def moved_record(new: AppPaths) -> str:
    """Return the message of the move's one record of the server's logs."""
    (record,) = [
        record
        for record in records(new.logs_dir, "app")
        if record["event"] == local_state.RECORD_EVENT
    ]
    assert record["level"] == "info"
    message: str = record["message"]
    return message


def test_local_state_move_carries_the_former_layout_on_one_file_system(
    former: Former, capsys: pytest.CaptureFixture[str]
) -> None:
    """The first command renames everything, keeps the jobs and prints no move."""
    # Act
    listed = jobs_listed(capsys, former.new)

    # Assert
    assert listed == [former.job_id]
    assert_moved(former)
    text = moved_record(former.new)
    assert f"from {former.old.data_dir} to {former.new.local_state}" in text
    assert f"renamed to {former.new.index_file}" in text
    assert f"renamed to {former.new.previews_dir}" in text
    assert f"{former.old.work_dir} (" in text
    assert "bytes) deleted" in text
    assert jobs_listed(capsys, former.new) == [former.job_id]
    assert len(records(former.new.logs_dir, "app")) == 1


def test_local_state_move_copies_across_file_systems(
    former: Former,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A rename that fails with EXDEV becomes a checked copy, then a deletion."""
    # Arrange
    across_file_systems(monkeypatch)

    # Act
    listed = jobs_listed(capsys, former.new)

    # Assert
    assert listed == [former.job_id]
    assert_moved(former)
    text = moved_record(former.new)
    assert f"copied to {former.new.index_file}" in text
    assert f"copied to {former.new.jobs_dir}" in text
    assert f"copied to {former.new.previews_dir}" in text
    with closing(sqlite3.connect(former.new.index_file)) as index:
        assert index.execute("PRAGMA quick_check").fetchall() == [("ok",)]


def test_local_state_move_carries_cancel_requests_and_drops_ended_locks(
    former: Former,
) -> None:
    """Job logs and cancel requests move; the lock of an ended supervisor goes."""
    # Act
    local_state.move(former.new)

    # Assert
    jobs = former.new.jobs_dir
    assert (jobs / f"{former.job_id}.log").is_file()
    assert (jobs / f"{former.job_id}.cancel").is_file()
    assert not (jobs / ENDED_OWNER).exists()
    assert local_state.pending(former.new) == ()


def assert_nothing_moved(former: Former) -> None:
    """Check that the former layout is whole and nothing reached the new places."""
    old, new = former.old, former.new
    assert old.index_file.is_file()
    assert (old.jobs_dir / f"{former.job_id}.log").is_file()
    assert (old.previews_dir / OBJECT).is_file()
    assert (old.cache_dir / PRODUCER_CACHE).is_file()
    assert (old.work_dir / "host_7_dead" / "copy.gpkg").is_file()
    assert not new.index_file.exists()
    assert not new.jobs_dir.exists()
    assert not new.previews_dir.exists()
    assert not new.cache_dir.exists()


def test_local_state_move_refuses_while_a_supervisor_holds_the_old_jobs(
    former: Former, capsys: pytest.CaptureFixture[str]
) -> None:
    """A running 0.8 server or command holds an owner lock: nothing moves."""
    # Arrange
    settings = SettingsService(ConfigStore(former.old.config_file), NoSources())

    # Act
    with JobSupervisor(former.old, settings):
        status = main(["jobs", "list"], registry=NoSources(), paths=former.new)
    out, err = capsys.readouterr()

    # Assert
    document = refusal(out, err, status)
    assert document["code"] == "conflict"
    assert document["details"]["reason"] == "local_state_in_use"
    assert document["details"]["path"] == str(
        former.old.jobs_dir / f"owner-{os.getpid()}.lock"
    )
    assert document["hint"] == (
        "Stop archiwista serve and every archiwista command, then start again."
    )
    assert err.startswith(f"Archiwista wciąż działa na {former.old.data_dir}")
    assert_nothing_moved(former)


def test_local_state_move_refuses_while_another_connection_holds_the_old_index(
    former: Former, capsys: pytest.CaptureFixture[str]
) -> None:
    """The old index cannot leave WAL while another process has it open."""
    # Arrange
    held = sqlite3.connect(former.old.index_file)
    held.execute("SELECT count(*) FROM jobs").fetchall()

    # Act
    try:
        status = main(["jobs", "list"], registry=NoSources(), paths=former.new)
    finally:
        held.close()
    out, err = capsys.readouterr()

    # Assert
    document = refusal(out, err, status)
    assert (document["code"], document["details"]["reason"]) == (
        "conflict",
        "local_state_in_use",
    )
    assert document["details"]["path"] == str(former.old.index_file)
    assert_nothing_moved(former)


def test_local_state_move_refuses_without_room_on_another_file_system(
    former: Former,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Files to copy need their size and 10 % more free: else nothing moves."""
    # Arrange
    data = former.old.data_dir

    def device(path: Path) -> int:
        return 1 if path.is_relative_to(data) else 2

    monkeypatch.setattr(local_state, "_device", device)
    monkeypatch.setattr(shutil, "disk_usage", lambda path: SimpleNamespace(free=4096))

    # Act
    status = main(["jobs", "list"], registry=NoSources(), paths=former.new)
    out, err = capsys.readouterr()

    # Assert
    document = refusal(out, err, status)
    assert (document["code"], document["details"]["reason"]) == ("io_error", "no_space")
    assert document["details"]["free_bytes"] == 4096
    assert document["details"]["needed_bytes"] > 4096
    assert_nothing_moved(former)


def test_local_state_move_copies_again_over_a_partial_copy(
    former: Former,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A ``.partial`` a crash left in the state folder is deleted and made again."""
    # Arrange
    across_file_systems(monkeypatch)
    partial = former.new.local_state / "index.sqlite.partial"
    partial.parent.mkdir(parents=True)
    partial.write_bytes(b"half of an index")

    # Act
    listed = jobs_listed(capsys, former.new)

    # Assert
    assert listed == [former.job_id]
    assert not partial.exists()
    assert_moved(former)


def test_local_state_move_deletes_an_old_index_beside_a_moved_one(
    former: Former, capsys: pytest.CaptureFixture[str]
) -> None:
    """A crash between the copy's rename and the deletion: the old one goes."""
    # Arrange
    old_size = former.old.index_file.stat().st_size
    former.new.local_state.mkdir(parents=True)
    shutil.copy2(former.old.index_file, former.new.index_file)
    moved = issue_one_time_token(former.new.index_file, "agent", minted_by=LOCAL_OWNER)
    moved_size = former.new.index_file.stat().st_size

    # Act
    jobs_listed(capsys, former.new)

    # Assert
    assert not former.old.index_file.exists()
    assert redeem_one_time_token(former.new.index_file, moved.token) is not None
    text = moved_record(former.new)
    assert (
        f"{former.old.index_file} ({old_size} bytes) deleted beside the moved"
        f" {former.new.index_file} ({moved_size} bytes)"
    ) in text


def test_local_state_move_waits_for_another_command_moving(
    former: Former, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two commands starting together: the second finds everything moved."""
    # Arrange
    moves: list[int] = []
    real = local_state._move

    def counted(paths: AppPaths, parts: list[local_state._Part]) -> None:
        moves.append(len(parts))
        # The other command reaches the lock meanwhile and waits for this one.
        time.sleep(0.2)
        real(paths, parts)

    monkeypatch.setattr(local_state, "_move", counted)
    second = threading.Thread(target=local_state.move, args=(former.new,))

    # Act
    second.start()
    local_state.move(former.new)
    second.join(timeout=60)

    # Assert
    assert moves == [5]
    assert local_state.pending(former.new) == ()


def test_local_state_real_serve_keeps_the_index_in_the_state_directory(
    tmp_path: Path,
) -> None:
    """``archiwista serve`` with ``XDG_STATE_HOME``: the index and logs lie there."""
    # Arrange
    work = tmp_path / "work"
    paths = serve_paths(work)

    # Act
    with serve_process(work, AppSettings()) as server:
        deadline = time.monotonic() + 30
        copy = paths.backup_dir / copy_name(date.today())
        while not copy.exists() and time.monotonic() < deadline:
            time.sleep(0.2)
        session = server.get("/session")

    # Assert
    assert session["actor"] == "local"
    assert paths.index_file == work / "state" / "nogat" / "archiwista" / "index.sqlite"
    assert paths.index_file.is_file()
    assert records(paths.logs_dir, "lifecycle")
    assert not (paths.data_dir / "index.sqlite").exists()
    assert paths.state_file.is_file()
    assert copy.is_file()
