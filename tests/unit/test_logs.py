"""The level of the log: options, variable and default (DEV-12.2)."""

import io
import logging
from pathlib import Path

import pytest

from archiwista.logs import (
    DEFAULT_LOG_LEVEL,
    ENV_LOG_LEVEL,
    SHARED_LOG_LEVEL,
    InvalidLogLevelError,
    configure_logging,
    process_log_level,
    resolve_log_level,
)
from archiwista.shared_settings import SharedSettings, SharedValue

FILE = Path("nogat.toml")
NO_FILE = SharedSettings(FILE, named=False, exists=False)
ERROR_IN_FILE = SharedSettings(
    FILE,
    named=False,
    exists=True,
    values={"log_level": SharedValue("log_level", "error", "nogat")},
)


def test_log_level_without_options_or_variable_is_warning() -> None:
    """Nothing asked for: warnings and errors only."""
    level = resolve_log_level(verbose=False, quiet=False, shared=NO_FILE, environ={})

    assert level == "warning"
    assert DEFAULT_LOG_LEVEL == "warning"


@pytest.mark.parametrize(
    ("verbose", "quiet", "environ", "expected"),
    [
        (True, False, {}, "debug"),
        (False, True, {}, "error"),
        (False, False, {ENV_LOG_LEVEL: "info"}, "info"),
        (False, False, {ENV_LOG_LEVEL: " DEBUG "}, "debug"),
        (False, False, {ENV_LOG_LEVEL: ""}, "warning"),
        # The option of this run beats the variable of the environment.
        (True, False, {ENV_LOG_LEVEL: "error"}, "debug"),
        (False, True, {ENV_LOG_LEVEL: "debug"}, "error"),
        (False, False, {SHARED_LOG_LEVEL: "info"}, "info"),
        (False, False, {ENV_LOG_LEVEL: "info", SHARED_LOG_LEVEL: "debug"}, "info"),
    ],
)
def test_log_level_option_beats_variable_beats_default(
    verbose: bool, quiet: bool, environ: dict[str, str], expected: str
) -> None:
    """The options first, then Archiwista's variable, then the shared one."""
    level = resolve_log_level(
        verbose=verbose, quiet=quiet, shared=NO_FILE, environ=environ
    )

    assert level == expected


def test_log_level_of_the_file_comes_after_the_variables() -> None:
    """``log_level`` of ``nogat.toml`` applies where no variable is set."""
    variable = {SHARED_LOG_LEVEL: "info"}

    of_file = resolve_log_level(
        verbose=False, quiet=False, shared=ERROR_IN_FILE, environ={}
    )
    of_variable = resolve_log_level(
        verbose=False, quiet=False, shared=ERROR_IN_FILE, environ=variable
    )

    assert (of_file, of_variable) == ("error", "info")


@pytest.mark.parametrize("variable", [ENV_LOG_LEVEL, SHARED_LOG_LEVEL])
def test_log_level_variable_naming_no_level_is_refused_with_its_value(
    variable: str,
) -> None:
    """A mistyped variable is an error, not a silent default."""
    with pytest.raises(InvalidLogLevelError) as refused:
        resolve_log_level(
            verbose=False, quiet=False, shared=NO_FILE, environ={variable: "loud"}
        )

    assert (refused.value.variable, refused.value.value) == (variable, "loud")


def test_process_log_level_reads_the_settings_or_keeps_the_default(
    tmp_path: Path,
) -> None:
    """A worker takes a valid level of its settings; a bad one never stops it."""
    file = tmp_path / "nogat.toml"
    file.touch()
    empty = {"NOGAT_CONFIG": str(file)}

    of_variable = process_log_level("info", empty | {ENV_LOG_LEVEL: "debug"})
    of_nothing = process_log_level("info", empty)
    of_a_bad_one = process_log_level("warning", empty | {SHARED_LOG_LEVEL: "loud"})
    file.write_text('[nogat]\nlog_level = "error"\n', encoding="utf-8")
    of_file = process_log_level("info", empty)

    assert (of_variable, of_nothing) == (logging.DEBUG, logging.INFO)
    assert (of_a_bad_one, of_file) == (logging.WARNING, logging.ERROR)


def test_configure_logging_writes_the_chosen_levels_to_the_stream() -> None:
    """The package's loggers write at the level and to the stream; one handler."""
    # Arrange
    stream = io.StringIO()
    configure_logging("debug", stream)
    configure_logging("warning", stream)
    logger = logging.getLogger("archiwista.logs_test")

    # Act
    logger.debug("hidden")
    logger.warning("shown")

    # Assert
    assert stream.getvalue() == "WARNING archiwista.logs_test: shown\n"
    assert len(logging.getLogger("archiwista").handlers) == 1
