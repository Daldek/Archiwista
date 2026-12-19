"""Where the local state waits to move, and SMB mounts where SQLite cannot write."""

from pathlib import Path

from archiwista.config import AppPaths
from archiwista.local_state import pending, share_problems

MOUNTINFO = (
    "22 1 8:1 / / rw,relatime - ext4 /dev/sda1 rw\n"
    "40 22 0:50 / /x-nas/data rw,relatime - cifs //nas/data rw,vers=3.1.1\n"
    "41 22 0:51 / /x-nas/state rw - cifs //nas/state rw,vers=3.1.1,posix\n"
    "42 22 0:52 / /x-nas/cache rw - smb3 //nas/cache rw,vers=3.1.1\n"
    "43 40 8:2 / /x-nas/data/usb rw - ext4 /dev/sdc1 rw\n"
)


def paths_under(root: str) -> AppPaths:
    """Return Archiwista's folders in ``<root>/data``, ``state`` and ``cache``."""
    return AppPaths(
        config_file=Path("/x-config/config.toml"),
        data_dir=Path(root) / "data" / "archiwista",
        state_home=Path(root) / "state" / "archiwista",
        cache_home=Path(root) / "cache" / "archiwista",
    )


def test_local_state_share_problems_names_smb_mounts_without_posix(
    tmp_path: Path,
) -> None:
    """SMB mounts without ``posix`` are named by their key; one with it is not."""
    # Arrange
    mountinfo = tmp_path / "mountinfo"
    mountinfo.write_text(MOUNTINFO, encoding="utf-8")
    paths = paths_under("/x-nas")

    # Act
    problems = share_problems(paths, mountinfo=mountinfo)

    # Assert
    assert [(p.key, p.path, p.mount.point, p.mount.filesystem) for p in problems] == [
        ("data_dir", paths.data_dir, Path("/x-nas/data"), "cifs"),
        ("cache_dir", paths.caches, Path("/x-nas/cache"), "smb3"),
    ]
    error = problems[0].error()
    assert (error.code, error.details["reason"]) == ("io_error", "sqlite_on_share")
    assert error.details["key"] == "data_dir"
    assert error.hint is not None and "[archiwista] data_dir" in error.hint


def test_local_state_share_problems_judges_the_mount_holding_each_folder(
    tmp_path: Path,
) -> None:
    """A local disk mounted inside a share holds what lies below it."""
    # Arrange
    mountinfo = tmp_path / "mountinfo"
    mountinfo.write_text(MOUNTINFO, encoding="utf-8")
    inside = AppPaths(
        config_file=Path("/x-config/config.toml"),
        data_dir=Path("/x-nas/data/usb/archiwista"),
    )

    # Act
    problems = share_problems(inside, mountinfo=mountinfo)
    unreadable = share_problems(inside, mountinfo=tmp_path / "missing")

    # Assert
    assert problems == ()
    assert unreadable == ()


def test_local_state_share_problems_names_one_folder_once(tmp_path: Path) -> None:
    """Paths without homes keep every SQLite file in the data folder: one line."""
    # Arrange
    mountinfo = tmp_path / "mountinfo"
    mountinfo.write_text(MOUNTINFO, encoding="utf-8")
    paths = AppPaths(
        config_file=Path("/x-config/config.toml"), data_dir=Path("/x-nas/data/a")
    )

    # Act
    problems = share_problems(paths, mountinfo=mountinfo)

    # Assert
    assert [(problem.key, problem.path) for problem in problems] == [
        ("data_dir", paths.data_dir)
    ]


def test_local_state_pending_names_what_lies_apart_from_its_home(
    tmp_path: Path,
) -> None:
    """Only entries of the data folder whose home is elsewhere wait for the move."""
    # Arrange
    data = tmp_path / "data"
    for name in ("index.sqlite", "jobs/1.log", "previews/cache.sqlite", "areas/a"):
        (data / name).parent.mkdir(parents=True, exist_ok=True)
        (data / name).write_bytes(b"")
    state_apart = AppPaths(
        config_file=tmp_path / "config.toml",
        data_dir=data,
        state_home=tmp_path / "state",
    )
    both_apart = AppPaths(
        config_file=tmp_path / "config.toml",
        data_dir=data,
        state_home=tmp_path / "state",
        cache_home=tmp_path / "cache",
    )
    none_apart = AppPaths(config_file=tmp_path / "config.toml", data_dir=data)

    # Act
    waiting = [pending(paths) for paths in (state_apart, both_apart, none_apart)]

    # Assert
    assert waiting == [
        (data / "index.sqlite", data / "jobs"),
        (data / "index.sqlite", data / "jobs", data / "previews"),
        (),
    ]
