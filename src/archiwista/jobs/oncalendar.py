"""Calendar events of systemd's ``OnCalendar`` syntax with a named time zone.

A download schedule says when to run as systemd's timers do (Nogat plan
``2026-12-12-archiwista-download-schedule``, D2), always with the time zone as
the last word: ``Mon..Fri *-*-* 22:00 Europe/Warsaw``, ``daily UTC``. The
subset of systemd.time(7) read here is ``[weekdays] [[year-]month-day]
[hour:minute[:second]] zone`` and the words ``minutely``, ``hourly``,
``daily``, ``weekly``, ``monthly``, ``yearly`` (``annually``), ``quarterly``
and ``semiannually`` before the zone. Weekdays are English names or their
abbreviations in any case, in lists (``,``) and ranges (``..``); a date or
time component is ``*``, a number, a list, a range ``a..b`` or a repetition
``a/s`` or ``a..b/s``. An omitted date is every day, an omitted time
``00:00:00``, an omitted second ``00``. Refused, each with its own catalog
message (`CalendarError`): a missing or unknown zone, the days from the end
of a month (``~``), fractions of a second, ``*/s``, values out of range,
anything else systemd does not read, and an expression that never elapses
in the years 1970 to 2199 (``*-02-30``) whatever the current time.

Elapses are computed on the wall clock of the zone as systemd computes them:
a local time that does not exist (the spring gap) is skipped, and a repeated
one (the autumn hour) elapses once, at its first occurrence. `normalized`
gives systemd's normalized form (``systemd-analyze calendar``) and
`describe_calendar` short words for people in the language of the call.
"""

import math
import re
from bisect import bisect_left, bisect_right
from calendar import monthrange
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from itertools import pairwise
from zoneinfo import ZoneInfo

from archiwista.messages import Lang, language, message, plural_form

__all__ = ["CalendarError", "CalendarEvent", "describe_calendar", "parse_calendar"]

# An instant before the first local midnight of 1970 and one after the last
# second of 2199 in every zone: no elapse lies outside them.
_BEFORE_ALL = datetime(1969, 12, 30, tzinfo=UTC)
_AFTER_ALL = datetime(2200, 1, 2, tzinfo=UTC)
_SHORTHANDS = frozenset(
    {
        "minutely",
        "hourly",
        "daily",
        "weekly",
        "monthly",
        "yearly",
        "annually",
        "quarterly",
        "semiannually",
    }
)
_WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_WEEKDAY_TITLES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_WEEKDAY_NAMES = {
    name: number
    for number, names in enumerate(
        (
            ("mon", "monday"),
            ("tue", "tuesday"),
            ("wed", "wednesday"),
            ("thu", "thursday"),
            ("fri", "friday"),
            ("sat", "saturday"),
            ("sun", "sunday"),
        )
    )
    for name in names
}
_MONTHS = (
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
)
_ITEM = re.compile(r"(\d{1,10})(?:\.\.(\d{1,10}))?(?:/(\d{1,10}))?")
_FRACTION = re.compile(r"\d\.\d")
_CALENDAR_CHARACTERS = re.compile(r"[0-9*,./:~-]+")
_WEEKDAY_WORD = re.compile(r"[A-Za-z]+(?:(?:,|\.\.|-)[A-Za-z]+)*,?")
# Times listed one by one in a description; more make a period or a pattern.
_FEW_TIMES = 4


class CalendarError(ValueError):
    """An expression Archiwista does not read.

    ``str(error)`` and ``args[0]`` are a catalog `Message` that names the
    expression and the reason.
    """


@dataclass(frozen=True, slots=True)
class _Field:
    name: str
    low: int
    high: int
    width: int


_YEAR = _Field("year", 1970, 2199, 4)
_MONTH = _Field("month", 1, 12, 2)
_DAY = _Field("day", 1, 31, 2)
_HOUR = _Field("hour", 0, 23, 2)
_MINUTE = _Field("minute", 0, 59, 2)
_SECOND = _Field("second", 0, 59, 2)


@dataclass(frozen=True, slots=True, order=True)
class _Part:
    """One item of a component, ordered as systemd sorts them.

    ``stop`` is -1 without a range and ``step`` 0 for a single value; a range
    without a step has the step 1.
    """

    start: int
    stop: int
    step: int


type _Chain = tuple[_Part, ...] | None
type _Items = list[tuple[str, _Part]] | None


@dataclass(frozen=True, slots=True)
class _Syntax:
    """A read expression: the normalized components (None is ``*``)."""

    weekdays: frozenset[int]
    year: _Chain
    month: _Chain
    day: _Chain
    hour: _Chain
    minute: _Chain
    second: tuple[_Part, ...]
    zone: str


@dataclass(frozen=True, slots=True)
class CalendarEvent:
    """When a schedule runs: the values of every component and the zone.

    Attributes
    ----------
    expression : str
        The expression as given, its whitespace collapsed.
    zone : str
        ``"UTC"`` or the IANA name of the zone, as given.
    weekdays : frozenset of int or None
        The days of the week, 0 for Monday to 6 for Sunday; None is any day.
    years, months, days : frozenset of int or None
        The years, months and days of a month; None is any.
    hours, minutes, seconds : tuple of int
        The hours, minutes and seconds: sorted, unique, never empty.
    """

    expression: str
    zone: str
    weekdays: frozenset[int] | None
    years: frozenset[int] | None
    months: frozenset[int] | None
    days: frozenset[int] | None
    hours: tuple[int, ...]
    minutes: tuple[int, ...]
    seconds: tuple[int, ...]

    def next_after(self, moment: datetime) -> datetime | None:
        """Return the first elapse strictly after ``moment``.

        Parameters
        ----------
        moment : datetime
            An aware moment.

        Returns
        -------
        datetime or None
            The elapse as an aware UTC datetime; None when there is none
            until the end of 2199.

        Raises
        ------
        ValueError
            If ``moment`` is naive.
        """
        _require_aware(moment)
        if moment >= _AFTER_ALL:
            return None
        zone = _tz(self.zone)
        local = max(moment, _BEFORE_ALL).astimezone(zone)
        wall, inclusive = local.replace(tzinfo=None), False
        if local.fold:
            # The second pass of a repeated hour: its times elapsed at the first.
            wall, inclusive = _old_wall(_shift(wall, zone), zone), True
        while (candidate := self._next_wall(wall, inclusive)) is not None:
            instant = candidate.replace(tzinfo=zone).astimezone(UTC)
            if instant.astimezone(zone).replace(tzinfo=None) == candidate:
                return instant
            # A time of the spring gap: search on from its end.
            wall, inclusive = _new_wall(_shift(candidate, zone), zone), True
        return None

    def last_until(self, moment: datetime) -> datetime | None:
        """Return the latest elapse at or before ``moment``.

        Parameters
        ----------
        moment : datetime
            An aware moment.

        Returns
        -------
        datetime or None
            The elapse as an aware UTC datetime; None when there is none
            since 1970.

        Raises
        ------
        ValueError
            If ``moment`` is naive.
        """
        _require_aware(moment)
        if moment < _BEFORE_ALL:
            return None
        zone = _tz(self.zone)
        local = min(moment, _AFTER_ALL).astimezone(zone)
        wall, inclusive = local.replace(tzinfo=None), True
        if local.fold:
            # Every time of a repeated hour elapsed at its first pass.
            wall, inclusive = _old_wall(_shift(wall, zone), zone), False
        while (candidate := self._previous_wall(wall, inclusive)) is not None:
            instant = candidate.replace(tzinfo=zone).astimezone(UTC)
            if instant.astimezone(zone).replace(tzinfo=None) == candidate:
                return instant
            # A time of the spring gap: search on from its start.
            wall, inclusive = _old_wall(_shift(candidate, zone), zone), False
        return None

    def normalized(self) -> str:
        """Return systemd's normalized form of the expression.

        It is the line "Normalized form" of ``systemd-analyze calendar``,
        e.g. ``Mon..Fri *-*-* 22:00:00 Europe/Warsaw``.
        """
        return _format(_read(self.expression))

    def _next_wall(self, start: datetime, inclusive: bool) -> datetime | None:
        """Return the first matching wall time at or after ``start``."""
        first = start.date()
        strict = not inclusive or start.microsecond > 0
        clock = _first_clock(self.hours, self.minutes, self.seconds, start, strict)
        for day in self._dates_from(first):
            if day != first:
                earliest = time(self.hours[0], self.minutes[0], self.seconds[0])
                return datetime.combine(day, earliest)
            if clock is not None:
                return datetime.combine(day, clock)
        return None

    def _previous_wall(self, end: datetime, inclusive: bool) -> datetime | None:
        """Return the last matching wall time at or before ``end``."""
        last = end.date()
        strict = not inclusive and end.microsecond == 0
        clock = _last_clock(self.hours, self.minutes, self.seconds, end, strict)
        for day in self._dates_until(last):
            if day != last:
                latest = time(self.hours[-1], self.minutes[-1], self.seconds[-1])
                return datetime.combine(day, latest)
            if clock is not None:
                return datetime.combine(day, clock)
        return None

    def _dates_from(self, first: date) -> Iterator[date]:
        """Yield the matching dates from ``first`` on, ascending."""
        years = _sorted(self.years, _YEAR)
        months = _sorted(self.months, _MONTH)
        days = _sorted(self.days, _DAY)
        for year in years[bisect_left(years, first.year) :]:
            since = first.month if year == first.year else 1
            for month in months[bisect_left(months, since) :]:
                start = first.day if (year, month) == (first.year, first.month) else 1
                length = monthrange(year, month)[1]
                for day in days[bisect_left(days, start) :]:
                    if day > length:
                        break
                    found = date(year, month, day)
                    if self.weekdays is None or found.weekday() in self.weekdays:
                        yield found

    def _dates_until(self, last: date) -> Iterator[date]:
        """Yield the matching dates up to ``last``, descending."""
        years = _sorted(self.years, _YEAR)
        months = _sorted(self.months, _MONTH)
        days = _sorted(self.days, _DAY)
        for year in reversed(years[: bisect_right(years, last.year)]):
            until = last.month if year == last.year else 12
            for month in reversed(months[: bisect_right(months, until)]):
                end = last.day if (year, month) == (last.year, last.month) else 31
                end = min(end, monthrange(year, month)[1])
                for day in reversed(days[: bisect_right(days, end)]):
                    found = date(year, month, day)
                    if self.weekdays is None or found.weekday() in self.weekdays:
                        yield found


def parse_calendar(text: str) -> CalendarEvent:
    """Read a calendar event of systemd's ``OnCalendar`` syntax with its zone.

    Parameters
    ----------
    text : str
        The expression, e.g. ``"Mon..Fri *-*-* 22:00 Europe/Warsaw"``.

    Returns
    -------
    CalendarEvent
        The event; its ``expression`` is ``text`` with whitespace collapsed.

    Raises
    ------
    CalendarError
        If Archiwista does not read the expression or it never elapses in
        the years 1970 to 2199; the message names the expression and why.
    """
    expression = " ".join(text.split())
    event = _event(expression, _read(expression))
    if event.next_after(_BEFORE_ALL) is None:
        raise CalendarError(message("calendar.never", expression=expression))
    return event


def describe_calendar(event: CalendarEvent, lang: Lang | None = None) -> str:
    """Describe when an event elapses in short words for people.

    Parameters
    ----------
    event : CalendarEvent
        The event.
    lang : {"en", "pl"} or None, optional
        Language of the text; the language of the running context by default.

    Returns
    -------
    str
        A catalog `Message`, e.g. "od poniedziałku do piątku o 22:00 (czas
        polski)" or "every 15 minutes (UTC)".
    """
    if lang is None:
        return _describe(event)
    with language(lang):
        return _describe(event)


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------


def _read(expression: str) -> _Syntax:
    """Read an expression whose whitespace is collapsed into its syntax."""
    if not expression:
        raise CalendarError(message("calendar.empty"))
    *head, last = expression.split(" ")
    zone = _read_zone(last, expression)
    if not head:
        raise CalendarError(
            message("calendar.zone_only", expression=expression, zone=zone)
        )
    if len(head) == 1 and head[0].lower() in _SHORTHANDS:
        return _shorthand(head[0].lower(), zone)
    words = iter(head)
    word = next(words, None)
    weekdays: frozenset[int] = frozenset()
    if word is not None and word[0].isalpha():
        weekdays = _read_weekdays(word, expression)
        word = next(words, None)
    year: _Items = None
    month: _Items = None
    day: _Items = None
    if word is not None and ":" not in word:
        year, month, day = _read_date(word, expression)
        word = next(words, None)
    hour = minute = second = _zero()
    if word is not None:
        hour, minute, second = _read_time(word, expression)
        word = next(words, None)
    if word is not None:
        raise CalendarError(
            message("calendar.unreadable", expression=expression, part=word)
        )
    return _Syntax(
        weekdays=_all_or_some(weekdays),
        year=_chain(year, _YEAR, expression),
        month=_chain(month, _MONTH, expression),
        day=_chain(day, _DAY, expression),
        hour=_chain(hour, _HOUR, expression),
        minute=_chain(minute, _MINUTE, expression),
        second=_chain(second, _SECOND, expression) or (),
        zone=zone,
    )


def _read_zone(word: str, expression: str) -> str:
    """Return the zone that the last word names."""
    if word.upper() == "UTC":
        return "UTC"
    if _calendar_word(word):
        raise CalendarError(message("calendar.zone_missing", expression=expression))
    try:
        ZoneInfo(word)
    except (KeyError, ValueError, OSError):
        raise CalendarError(
            message("calendar.zone_unknown", expression=expression, zone=word)
        ) from None
    return word


def _calendar_word(word: str) -> bool:
    """Whether a word is a part of a calendar event rather than a zone."""
    if word.lower() in _SHORTHANDS or _CALENDAR_CHARACTERS.fullmatch(word):
        return True
    if _WEEKDAY_WORD.fullmatch(word) is None:
        return False
    names = re.split(r",|\.\.|-", word.rstrip(","))
    return all(name.lower() in _WEEKDAY_NAMES for name in names)


def _shorthand(name: str, zone: str) -> _Syntax:
    """Return the syntax of one of the words systemd reads as an event."""
    zero = (_Part(0, -1, 0),)
    first = (_Part(1, -1, 0),)
    months: dict[str, tuple[int, ...]] = {
        "yearly": (1,),
        "annually": (1,),
        "quarterly": (1, 4, 7, 10),
        "semiannually": (1, 7),
    }
    month = months.get(name)
    return _Syntax(
        weekdays=frozenset({0}) if name == "weekly" else frozenset(),
        year=None,
        month=None if month is None else tuple(_Part(m, -1, 0) for m in month),
        day=first if name in {"monthly", *months} else None,
        hour=None if name in {"minutely", "hourly"} else zero,
        minute=None if name == "minutely" else zero,
        second=zero,
        zone=zone,
    )


def _read_weekdays(word: str, expression: str) -> frozenset[int]:
    """Read the weekdays of a list such as ``Mon..Wed,Fri``."""
    items = word.split(",")
    if len(items) > 1 and not items[-1]:
        items.pop()  # a closing comma, as systemd allows
    found: set[int] = set()
    for item in items:
        bounds = item.split("..") if ".." in item else item.split("-")
        if len(bounds) > 2 or not all(bounds):
            raise CalendarError(
                message("calendar.unreadable", expression=expression, part=item or word)
            )
        numbers = [_weekday(name, expression) for name in bounds]
        if numbers[0] > numbers[-1]:
            raise CalendarError(
                message("calendar.range_reversed", expression=expression, part=item)
            )
        found.update(range(numbers[0], numbers[-1] + 1))
    return frozenset(found)


def _weekday(name: str, expression: str) -> int:
    number = _WEEKDAY_NAMES.get(name.lower())
    if number is None:
        raise CalendarError(
            message("calendar.weekday_unknown", expression=expression, part=name)
        )
    return number


def _read_date(word: str, expression: str) -> tuple[_Items, _Items, _Items]:
    """Read ``[year-]month-day``."""
    if "~" in word:
        raise CalendarError(message("calendar.last_days", expression=expression))
    parts = word.split("-")
    if len(parts) == 2:
        parts.insert(0, "*")
    if len(parts) != 3:
        raise CalendarError(
            message("calendar.unreadable", expression=expression, part=word)
        )
    year, month, day = (
        _read_items(part, field, word, expression)
        for part, field in zip(parts, (_YEAR, _MONTH, _DAY), strict=True)
    )
    return year, month, day


def _read_time(word: str, expression: str) -> tuple[_Items, _Items, _Items]:
    """Read ``hour:minute[:second]``."""
    parts = word.split(":")
    if len(parts) == 2:
        parts.append("00")
    if len(parts) != 3:
        raise CalendarError(
            message("calendar.unreadable", expression=expression, part=word)
        )
    hour, minute, second = (
        _read_items(part, field, word, expression)
        for part, field in zip(parts, (_HOUR, _MINUTE, _SECOND), strict=True)
    )
    return hour, minute, second


def _read_items(text: str, field: _Field, word: str, expression: str) -> _Items:
    """Read one component: ``*`` (None) or its items with their text."""
    if text == "*":
        # systemd keeps "*" of the seconds as the repetition 0/1.
        return [(text, _Part(0, -1, 1))] if field is _SECOND else None
    if text.startswith("*/"):
        raise CalendarError(
            message("calendar.star_step", expression=expression, part=text)
        )
    items: list[tuple[str, _Part]] = []
    for item in text.split(","):
        match = _ITEM.fullmatch(item)
        if match is None:
            if field is _SECOND and _FRACTION.search(item):
                raise CalendarError(
                    message("calendar.fraction", expression=expression, part=item)
                )
            raise CalendarError(
                message("calendar.unreadable", expression=expression, part=item or word)
            )
        start = int(match[1])
        stop = -1 if match[2] is None else int(match[2])
        step = int(match[3]) if match[3] is not None else (1 if stop >= 0 else 0)
        if match[3] is not None and step == 0:
            raise CalendarError(
                message("calendar.step_zero", expression=expression, part=item)
            )
        if field is _YEAR:
            start, stop = _century(start), _century(stop)
        items.append((item, _Part(start, stop, step)))
    return items


def _century(year: int) -> int:
    """Return a year as systemd reads it: 0 to 69 are 2000 on, 70 to 99 1900 on."""
    if 0 <= year < 70:
        return year + 2000
    if 70 <= year < 100:
        return year + 1900
    return year


def _zero() -> _Items:
    return [("00", _Part(0, -1, 0))]


def _all_or_some(weekdays: frozenset[int]) -> frozenset[int]:
    """Return no weekdays (any day) for all seven, as systemd does."""
    return frozenset() if len(weekdays) == len(_WEEKDAYS) else weekdays


def _chain(items: _Items, field: _Field, expression: str) -> _Chain:
    """Normalize and check the items of a component as systemd does."""
    if items is None:
        return None
    parts: set[_Part] = set()
    for text, read in items:
        part = _normalize(read)
        for value in (part.start, part.stop):
            if value != -1 and not field.low <= value <= field.high:
                raise CalendarError(
                    message(
                        "calendar.out_of_range",
                        field=message(f"calendar.field_{field.name}"),
                        value=value,
                        expression=expression,
                        low=field.low,
                        high=field.high,
                    )
                )
        if part.stop != -1 and part.stop < part.start:
            raise CalendarError(
                message("calendar.range_reversed", expression=expression, part=text)
            )
        if part.stop == -1 and part.step and part.start + part.step > field.high:
            raise CalendarError(
                message(
                    "calendar.step_too_long",
                    expression=expression,
                    part=text,
                    high=field.high,
                )
            )
        parts.add(part)
    return tuple(sorted(parts))


def _normalize(part: _Part) -> _Part:
    """Normalize an item as systemd's ``normalize_chain`` does.

    A range ends at its last repetition, and a repetition that never repeats
    is its first value alone.
    """
    start, stop, step = part.start, part.stop, part.step
    if stop > start and step > 0:
        stop -= (stop - start) % step
    if (stop > start and step > 0 and start + step > stop) or start == stop:
        return _Part(start, -1, 0)
    return _Part(start, stop, step)


def _event(expression: str, syntax: _Syntax) -> CalendarEvent:
    """Return the event of a read expression."""
    return CalendarEvent(
        expression=expression,
        zone=syntax.zone,
        weekdays=syntax.weekdays or None,
        years=_some(syntax.year, _YEAR),
        months=_some(syntax.month, _MONTH),
        days=_some(syntax.day, _DAY),
        hours=tuple(_values(syntax.hour, _HOUR)),
        minutes=tuple(_values(syntax.minute, _MINUTE)),
        seconds=tuple(_values(syntax.second, _SECOND)),
    )


def _values(chain: _Chain, field: _Field) -> list[int]:
    """Return the sorted values of a component."""
    if chain is None:
        return list(range(field.low, field.high + 1))
    values: set[int] = set()
    for part in chain:
        if part.step == 0:
            values.add(part.start)
        else:
            stop = field.high if part.stop == -1 else part.stop
            values.update(range(part.start, stop + 1, part.step))
    return sorted(values)


def _some(chain: _Chain, field: _Field) -> frozenset[int] | None:
    """Return the values of a date component, None when it is any."""
    values = _values(chain, field)
    return None if len(values) == field.high - field.low + 1 else frozenset(values)


# --------------------------------------------------------------------------
# Elapses
# --------------------------------------------------------------------------


def _require_aware(moment: datetime) -> None:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError(f"An aware datetime is needed, not {moment!r}")


def _tz(zone: str) -> tzinfo:
    return UTC if zone == "UTC" else ZoneInfo(zone)


def _sorted(values: frozenset[int] | None, field: _Field) -> Sequence[int]:
    return range(field.low, field.high + 1) if values is None else sorted(values)


def _first_clock(
    hours: Sequence[int],
    minutes: Sequence[int],
    seconds: Sequence[int],
    after: datetime,
    strict: bool,
) -> time | None:
    """Return the first matching time of a day at or (``strict``) after ``after``."""
    hour, minute, second = after.hour, after.minute, after.second
    i = bisect_left(hours, hour)
    if i < len(hours) and hours[i] == hour:
        j = bisect_left(minutes, minute)
        if j < len(minutes) and minutes[j] == minute:
            k = (bisect_right if strict else bisect_left)(seconds, second)
            if k < len(seconds):
                return time(hour, minute, seconds[k])
            j += 1
        if j < len(minutes):
            return time(hour, minutes[j], seconds[0])
        i += 1
    if i < len(hours):
        return time(hours[i], minutes[0], seconds[0])
    return None


def _last_clock(
    hours: Sequence[int],
    minutes: Sequence[int],
    seconds: Sequence[int],
    before: datetime,
    strict: bool,
) -> time | None:
    """Return the last matching time of a day at or (``strict``) before ``before``."""
    hour, minute, second = before.hour, before.minute, before.second
    i = bisect_right(hours, hour) - 1
    if i >= 0 and hours[i] == hour:
        j = bisect_right(minutes, minute) - 1
        if j >= 0 and minutes[j] == minute:
            k = (bisect_left if strict else bisect_right)(seconds, second) - 1
            if k >= 0:
                return time(hour, minute, seconds[k])
            j -= 1
        if j >= 0:
            return time(hour, minutes[j], seconds[-1])
        i -= 1
    if i >= 0:
        return time(hours[i], minutes[-1], seconds[-1])
    return None


def _shift(wall: datetime, zone: tzinfo) -> datetime:
    """Return the change of offset that repeats or skips the naive ``wall``.

    The two readings of a repeated or skipped wall time lie on both sides of
    the change; it is found to the second between them (zones change on
    whole seconds).
    """
    first = wall.replace(tzinfo=zone, fold=0).timestamp()
    second = wall.replace(tzinfo=zone, fold=1).timestamp()
    low, high = math.floor(min(first, second)), math.floor(max(first, second))
    offset = datetime.fromtimestamp(high, zone).utcoffset()
    while high - low > 1:
        middle = (low + high) // 2
        if datetime.fromtimestamp(middle, zone).utcoffset() == offset:
            high = middle
        else:
            low = middle
    return datetime.fromtimestamp(high, UTC)


def _old_wall(change: datetime, zone: tzinfo) -> datetime:
    """Return the wall time of a change on the clock before it.

    It ends a repeated hour and starts a skipped one.
    """
    offset = (change - timedelta(seconds=1)).astimezone(zone).utcoffset()
    return change.replace(tzinfo=None) + (offset or timedelta())


def _new_wall(change: datetime, zone: tzinfo) -> datetime:
    """Return the wall time of a change on the clock after it (a gap's end)."""
    return change.astimezone(zone).replace(tzinfo=None)


# --------------------------------------------------------------------------
# The normalized form
# --------------------------------------------------------------------------


def _format(syntax: _Syntax) -> str:
    words = []
    if syntax.weekdays:
        pieces: list[str] = []
        for run in _runs(sorted(syntax.weekdays)):
            names = [_WEEKDAY_TITLES[day] for day in run]
            pieces.extend([f"{names[0]}..{names[-1]}"] if len(run) > 2 else names)
        words.append(",".join(pieces))
    words.append(
        "-".join(
            _format_chain(chain, field)
            for chain, field in (
                (syntax.year, _YEAR),
                (syntax.month, _MONTH),
                (syntax.day, _DAY),
            )
        )
    )
    second = (
        "*"
        if syntax.second == (_Part(0, -1, 1),)
        else _format_chain(syntax.second, _SECOND)
    )
    hour = _format_chain(syntax.hour, _HOUR)
    words.append(f"{hour}:{_format_chain(syntax.minute, _MINUTE)}:{second}")
    words.append(syntax.zone)
    return " ".join(words)


def _format_chain(chain: _Chain, field: _Field) -> str:
    if chain is None:
        return "*"
    texts = []
    for part in chain:
        text = f"{part.start:0{field.width}d}"
        if part.stop != -1:
            text += f"..{part.stop:0{field.width}d}"
        if part.step > 0 and not (part.stop != -1 and part.step == 1):
            text += f"/{part.step}"
        texts.append(text)
    return ",".join(texts)


def _runs(values: Sequence[int]) -> list[list[int]]:
    """Split sorted values into runs of consecutive ones."""
    runs: list[list[int]] = []
    for value in values:
        if runs and runs[-1][-1] + 1 == value:
            runs[-1].append(value)
        else:
            runs.append([value])
    return runs


# --------------------------------------------------------------------------
# Descriptions
# --------------------------------------------------------------------------


def _describe(event: CalendarEvent) -> str:
    """Describe an event in the language of the running context."""
    days = _days_text(event)
    times, periodic = _times_text(event)
    if not days and not periodic:
        days = [message("calendar.every_day")]
    text = times
    for part in reversed(days):
        text = message("calendar.words", first=part, second=text)
    zone = message("calendar.zone_warsaw") if event.zone == "Europe/Warsaw" else ""
    return message("calendar.zoned", text=text, zone=zone or event.zone)


def _days_text(event: CalendarEvent) -> list[str]:
    """Return the words for the days of an event; none for every day."""
    parts: list[str] = []
    if event.weekdays is not None:
        parts.append(_weekdays_text(sorted(event.weekdays)))
    months = None if event.months is None else sorted(event.months)
    days = None if event.days is None else sorted(event.days)
    if days is None:
        if months is not None:
            if not parts:
                parts.append(message("calendar.every_day"))
            parts.append(_months_in_text(months))
    elif months is None:
        if len(days) == 1:
            parts.append(message("calendar.day_of_every_month", day=days[0]))
        else:
            parts.append(
                message("calendar.days_of_every_month", days=_numbers(days, 1))
            )
    else:
        names = _list([message(f"calendar.month_of_{_MONTHS[m - 1]}") for m in months])
        if len(days) == 1:
            parts.append(message("calendar.date_of_months", day=days[0], months=names))
        else:
            text = _numbers(days, 1)
            parts.append(message("calendar.days_of_months", days=text, months=names))
    if event.years is not None:
        if not parts:
            parts.append(message("calendar.every_day"))
        years = sorted(event.years)
        if len(years) == 1:
            parts.append(message("calendar.in_year", year=years[0]))
        else:
            parts.append(message("calendar.in_years", years=_numbers(years, 4)))
    return parts


def _weekdays_text(weekdays: Sequence[int]) -> str:
    """Return "on Mondays and Thursdays", "Monday to Friday" and the like."""
    items: list[str] = []
    opens = True
    for run in _runs(weekdays):
        if len(run) > 2:
            first = message(f"calendar.weekday_range_{_WEEKDAYS[run[0]]}")
            last = message(f"calendar.weekday_range_{_WEEKDAYS[run[-1]]}")
            items.append(message("calendar.weekdays_range", first=first, last=last))
            opens = True
            continue
        for day in run:
            if opens:
                items.append(message(f"calendar.weekday_on_{_WEEKDAYS[day]}"))
            else:
                items.append(message(f"calendar.weekday_then_{_WEEKDAYS[day]}"))
            opens = False
    return _list(items)


def _months_in_text(months: Sequence[int]) -> str:
    """Return "in July and August" and the like."""
    items = [message(f"calendar.month_in_{_MONTHS[months[0] - 1]}")]
    items.extend(message(f"calendar.month_then_{_MONTHS[m - 1]}") for m in months[1:])
    return _list(items)


def _times_text(event: CalendarEvent) -> tuple[str, bool]:
    """Return the words for the times of a day and whether they are a period.

    A period ("every 15 minutes") needs no "every day" before it.
    """
    hours, minutes, seconds = event.hours, event.minutes, event.seconds
    shown = seconds != (0,)
    if len(hours) * len(minutes) * len(seconds) <= _FEW_TIMES:
        clocks = [
            _clock(hour, minute, second, shown)
            for hour in hours
            for minute in minutes
            for second in seconds
        ]
        return message("calendar.at_times", times=_list(clocks)), False
    if len(seconds) > 1:
        step = _regular(seconds, 60)
        if step is None or len(minutes) < 60 or len(hours) < 24:
            return _pattern(hours, minutes, seconds), False
        period = _every("seconds", step)
        if seconds[0] == 0:
            return period, True
        first, last = _clock(0, 0, seconds[0], True), _clock(23, 59, seconds[-1], True)
        return _between(period, first, last), True
    second = seconds[0]
    if len(minutes) > 1:
        step = _step(minutes)
        regular = _regular(minutes, 60)
        if step is not None and (len(hours) == 1 or (_step(hours) == 1 and regular)):
            period = _every("minutes", step)
            if len(hours) == 24 and regular and minutes[0] == 0 and not shown:
                return period, True
            first = _clock(hours[0], minutes[0], second, shown)
            last = _clock(hours[-1], minutes[-1], second, shown)
            return _between(period, first, last), True
        every = _regular(hours, 24)
        if len(minutes) <= _FEW_TIMES and every is not None and hours[0] == 0:
            marks = _list([_mark(minute, second, shown) for minute in minutes])
            period = _every("hours", every)
            return message("calendar.period_at", period=period, marks=marks), True
        return _pattern(hours, minutes, seconds), False
    minute = minutes[0]
    step = _step(hours)
    if step is None:
        return _pattern(hours, minutes, seconds), False
    period = _every("hours", step)
    if _regular(hours, 24) is not None and hours[0] == 0:
        if minute == 0 and not shown:
            return period, True
        marks = _mark(minute, second, shown)
        return message("calendar.period_at", period=period, marks=marks), True
    first = _clock(hours[0], minute, second, shown)
    last = _clock(hours[-1], minute, second, shown)
    return _between(period, first, last), True


def _every(unit: str, count: int) -> str:
    form = plural_form(count)
    if unit == "hours":
        return message(f"calendar.every_hours_{form}", count=count)
    if unit == "minutes":
        return message(f"calendar.every_minutes_{form}", count=count)
    return message(f"calendar.every_seconds_{form}", count=count)


def _between(period: str, first: str, last: str) -> str:
    return message("calendar.period_between", period=period, first=first, last=last)


def _pattern(
    hours: Sequence[int], minutes: Sequence[int], seconds: Sequence[int]
) -> str:
    """Return the hours, minutes and seconds one by one."""
    if seconds == (0,):
        return message(
            "calendar.at_hours_minutes",
            hours=_numbers(hours, 2),
            minutes=_numbers(minutes, 2),
        )
    return message(
        "calendar.at_hours_minutes_seconds",
        hours=_numbers(hours, 2),
        minutes=_numbers(minutes, 2),
        seconds=_numbers(seconds, 2),
    )


def _clock(hour: int, minute: int, second: int, shown: bool) -> str:
    text = f"{hour:02d}:{minute:02d}"
    return f"{text}:{second:02d}" if shown else text


def _mark(minute: int, second: int, shown: bool) -> str:
    return f":{minute:02d}:{second:02d}" if shown else f":{minute:02d}"


def _step(values: Sequence[int]) -> int | None:
    """Return the difference of evenly spaced values (at least two)."""
    if len(values) < 2:
        return None
    steps = {later - earlier for earlier, later in pairwise(values)}
    return steps.pop() if len(steps) == 1 else None


def _regular(values: Sequence[int], cycle: int) -> int | None:
    """Return the step of values evenly spaced around a clock of ``cycle``."""
    step = _step(values)
    if step is None or cycle % step or len(values) != cycle // step:
        return None
    return step


def _numbers(values: Sequence[int], width: int) -> str:
    """Return values as "1–7 and 15", "00, 15, …, 45" and the like."""
    step = _step(values)
    if step is not None and step > 1 and len(values) > _FEW_TIMES:
        first, second, last = (f"{v:0{width}d}" for v in (*values[:2], values[-1]))
        return f"{first}, {second}, …, {last}"
    items: list[str] = []
    for run in _runs(values):
        if len(run) > 2:
            items.append(f"{run[0]:0{width}d}–{run[-1]:0{width}d}")
        else:
            items.extend(f"{value:0{width}d}" for value in run)
    return _list(items)


def _list(items: Sequence[str]) -> str:
    """Join items as "a, b and c" in the language of the context."""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return message("calendar.list_pair", first=items[0], last=items[1])
    return message("calendar.list_more", first=items[0], rest=_list(items[1:]))
