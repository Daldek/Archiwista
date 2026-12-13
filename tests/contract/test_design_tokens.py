"""The interface takes its look from Nogat's tokens (DEV-15.3, A-ADR-068).

Every colour, type size, radius and control height of ``web/`` comes from Nogat's
``tokens.css`` (copied byte for byte in ``web/nogat/``) or from mixes of its
tokens. The maps' data colours are the one exception: Archiwista's own variables
``--map-*`` in one block of ``styles.css``, each ``light-dark(<light>, <dark>)``.
The files are read as the browser gets them: no colour literal and no type size in
px outside ``web/nogat/``, ``web/vendor/`` and that block, and what a map draws as
a line or a name stands out from the kit's grey base map in both themes (WCAG 2.2
SC 1.4.11 and 1.4.3).
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WEB = REPO / "src" / "archiwista" / "web"
STYLES = WEB / "styles.css"
BASEMAPS = WEB / "nogat" / "nogat-basemaps.css"
# Copies of Nogat and third-party libraries: their own colours and sizes.
COPIES = ("nogat", "vendor")
# The comment that opens the block of the data colours in styles.css.
DATA_BLOCK = "/* ---------- the map's data colours"
HEX = re.compile(r"(?<![&\w])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")
FUNCTION = re.compile(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(")
NAMED = re.compile(
    r"\b(?:white|black|red|green|blue|gray|grey|silver|orange|yellow|purple|navy|teal"
    r"|maroon|lime|aqua|fuchsia|olive)\b"
)
PX_SIZE = re.compile(r"font-size\s*:\s*[\d.]+px|\bfont\s*:[^;{}]*?\b[\d.]+px")
COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
# What a map draws as a line or an outline (3:1, SC 1.4.11); fills lie inside lines.
LINES = (
    "--map-footprint",
    "--map-cell",
    "--map-hover",
    "--map-sheet",
    "--map-area",
    "--map-own",
    "--map-preview",
    "--map-features",
    "--map-station-line",
    "--map-groundwater-line",
    "--map-continuous-line",
    "--map-gaps-line",
    "--map-no-data-line",
    "--map-unknown-line",
    "--map-cluster-line",
)
# The kit's grey base map: the areas a map's data lie on, in each theme.
GREYS = ("bg", "landuse", "water")


def interface_files() -> list[Path]:
    """Return Archiwista's own stylesheets, modules and pages, the copies left out."""
    return sorted(
        path
        for path in WEB.rglob("*")
        if path.suffix in {".css", ".js", ".mjs", ".html"}
        and not set(path.relative_to(WEB).parts) & set(COPIES)
    )


def data_block_span(text: str) -> tuple[int, int]:
    """Return where the block of the data colours starts and ends in ``styles.css``."""
    start = text.index(DATA_BLOCK)
    end = text.index("}", text.index(":root", start)) + 1
    return start, end


def checked_text(path: Path) -> str:
    """Return a file's text, without the block of the data colours of ``styles.css``."""
    text = path.read_text(encoding="utf-8")
    if path == STYLES:
        start, end = data_block_span(text)
        text = text[:start] + "\n" * text.count("\n", start, end) + text[end:]
    return text


def found(pattern: re.Pattern[str], path: Path, text: str) -> list[str]:
    """Return ``<file>:<line>: <match>`` for each match of ``pattern`` in ``text``."""
    name = path.relative_to(WEB).as_posix()
    return [
        f"{name}:{text.count(chr(10), 0, match.start()) + 1}: {match.group(0)}"
        for match in pattern.finditer(text)
    ]


def named_colours(path: Path, text: str) -> list[str]:
    """Return the named colours in the declarations of a stylesheet."""
    if path.suffix != ".css":
        return []
    declarations = [
        part.split(":", 1)[1]
        for body in re.findall(r"\{([^{}]*)\}", COMMENT.sub("", text))
        for part in body.split(";")
        if ":" in part
    ]
    name = path.relative_to(WEB).as_posix()
    return [
        f"{name}: {match.group(0)}"
        for value in declarations
        for match in NAMED.finditer(value)
    ]


def split_pair(value: str) -> tuple[str, str]:
    """Return the two arguments of ``light-dark(<a>, <b>)``."""
    inner = re.fullmatch(r"light-dark\((.*)\)", value.strip())
    assert inner, value
    depth = 0
    for index, char in enumerate(inner.group(1)):
        depth += {"(": 1, ")": -1}.get(char, 0)
        if char == "," and depth == 0:
            return inner.group(1)[:index].strip(), inner.group(1)[index + 1 :].strip()
    raise AssertionError(value)


def data_colours() -> dict[str, tuple[str, str]]:
    """Return each data colour of ``styles.css`` with its light and dark value."""
    text = STYLES.read_text(encoding="utf-8")
    start, end = data_block_span(text)
    body = COMMENT.sub("", text[start:end])
    body = body[body.index("{") + 1 : body.rindex("}")]
    declarations = [part.strip() for part in body.split(";") if part.strip()]
    return {
        name.strip(): split_pair(value)
        for name, value in (part.split(":", 1) for part in declarations)
    }


def basemap_greys(selector: str) -> dict[str, str]:
    """Return the kit's grey base map of one theme: ``bg``, ``landuse``, ``water``."""
    text = BASEMAPS.read_text(encoding="utf-8")
    block = re.search(re.escape(selector) + r"\s*\{([^{}]*)\}", text)
    assert block, selector
    values = dict(re.findall(r"--nogat-basemap-([\w-]+):\s*([^;]+);", block.group(1)))
    return {name: values[name] for name in GREYS}


def rgba(colour: str) -> tuple[float, float, float, float]:
    """Return a hex or ``rgba()`` colour: red, green, blue from 0 to 255, alpha."""
    if colour.startswith("#"):
        digits = colour[1:]
        if len(digits) == 3:
            digits = "".join(char * 2 for char in digits)
        channels = [float(int(digits[i : i + 2], 16)) for i in (0, 2, 4)]
        return channels[0], channels[1], channels[2], 1.0
    parts = re.fullmatch(r"rgba\(([\d.]+), ([\d.]+), ([\d.]+), ([\d.]+)\)", colour)
    assert parts, colour
    red, green, blue, alpha = (float(part) for part in parts.groups())
    return red, green, blue, alpha


def over(colour: str, background: str) -> tuple[float, float, float]:
    """Return ``colour`` laid over an opaque ``background``."""
    *top, alpha = rgba(colour)
    *bottom, _ = rgba(background)
    red, green, blue = (
        alpha * upper + (1 - alpha) * lower
        for upper, lower in zip(top, bottom, strict=True)
    )
    return red, green, blue


def luminance(red: float, green: float, blue: float) -> float:
    """Return the relative luminance of an sRGB colour (WCAG 2.2)."""

    def linear(channel: float) -> float:
        value = channel / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)


def contrast(colour: str, background: str, ground: str) -> float:
    """Return the contrast ratio (WCAG 2.2) of two colours laid over ``ground``."""
    lighter, darker = sorted(
        (luminance(*over(colour, ground)), luminance(*over(background, ground))),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)


def test_interface_files_hold_no_colour_literal_outside_the_data_colours() -> None:
    """A colour of the interface is a token's; only the maps' block names its own."""
    # Arrange
    files = interface_files()

    # Act
    literals = [
        literal
        for path in files
        for text in [checked_text(path)]
        for literal in [
            *found(HEX, path, text),
            *found(FUNCTION, path, text),
            *named_colours(path, text),
        ]
    ]

    # Assert
    assert STYLES in files
    assert literals == []


def test_interface_files_set_no_type_size_in_px() -> None:
    """Type sizes are the tokens ``--text-*``, never pixels of a file's own."""
    # Arrange
    files = interface_files()

    # Act
    sizes = [
        size for path in files for size in found(PX_SIZE, path, checked_text(path))
    ]

    # Assert
    assert sizes == []


def test_every_data_colour_has_a_light_and_a_dark_value() -> None:
    """The block holds only ``--map-*`` colours, each light, then dark."""
    # Act
    colours = data_colours()

    # Assert
    assert set(LINES) <= set(colours)
    assert all(name.startswith("--map-") for name in colours)
    for light, dark in colours.values():
        assert (HEX.fullmatch(light) or FUNCTION.match(light)) and rgba(light)
        assert (HEX.fullmatch(dark) or FUNCTION.match(dark)) and rgba(dark)


def test_map_lines_and_names_stand_out_from_the_base_map_in_both_themes() -> None:
    """Lines reach 3:1 and the map's names 4.5:1 on their halo, over every grey."""
    # Arrange
    colours = data_colours()
    themes = {
        "light": (0, basemap_greys(":root")),
        "dark": (1, basemap_greys(':root[data-theme="dark"]')),
    }

    # Act
    low: list[str] = []
    for theme, (side, greys) in themes.items():
        for grey, ground in greys.items():
            ratios = {
                line: contrast(colours[line][side], ground, ground) for line in LINES
            }
            label, halo = colours["--map-label"][side], colours["--map-halo"][side]
            names = contrast(label, halo, ground)
            low += [
                f"{line} on {grey} ({theme}): {ratio:.2f}"
                for line, ratio in ratios.items()
                if ratio < 3
            ]
            if names < 4.5:
                low.append(
                    f"--map-label on its halo over {grey} ({theme}): {names:.2f}"
                )

    # Assert
    assert low == []
