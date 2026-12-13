"""Calendar events of systemd's OnCalendar syntax: reading, elapses, words.

The expected normalized forms and elapses are the answers of
``systemd-analyze calendar`` (systemd 257) for the same expressions.
"""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from archiwista.jobs.oncalendar import (
    CalendarError,
    CalendarEvent,
    describe_calendar,
    parse_calendar,
)
from archiwista.messages import Message, language

BASE = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)


def _at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def _elapses(event: CalendarEvent, base: datetime, count: int) -> list[str]:
    found: list[str] = []
    moment: datetime | None = base
    while moment is not None and len(found) < count:
        moment = event.next_after(moment)
        if moment is not None:
            found.append(moment.strftime("%Y-%m-%d %H:%M:%S"))
    return found


@pytest.mark.parametrize(
    ("text", "normalized"),
    [
        ("Sat 07:00 Europe/Warsaw", "Sat *-*-* 07:00:00 Europe/Warsaw"),
        ("*:0/15 UTC", "*-*-* *:00/15:00 UTC"),
        ("quarterly UTC", "*-01,04,07,10-01 00:00:00 UTC"),
        ("Mon..Wed,Fri 07:00 UTC", "Mon..Wed,Fri *-*-* 07:00:00 UTC"),
        ("*-*-1..10/3 UTC", "*-*-01..10/3 00:00:00 UTC"),
        ("*-*-1..11/3 UTC", "*-*-01..10/3 00:00:00 UTC"),
        ("Mon-Fri 7:0 UTC", "Mon..Fri *-*-* 07:00:00 UTC"),
        ("Mon, 7:0 UTC", "Mon *-*-* 07:00:00 UTC"),
        ("mon,TUE,wednesday 08:00 UTC", "Mon..Wed *-*-* 08:00:00 UTC"),
        ("Monday..Friday 22:00 Europe/Warsaw", "Mon..Fri *-*-* 22:00:00 Europe/Warsaw"),
        ("Mon..Sun 08:00 UTC", "*-*-* 08:00:00 UTC"),
        ("Mon,Tue 08:00 UTC", "Mon,Tue *-*-* 08:00:00 UTC"),
        ("Mon,Wed..Fri,Sun UTC", "Mon,Wed..Fri,Sun *-*-* 00:00:00 UTC"),
        ("  Mon   *-*-*  07:00   utc ", "Mon *-*-* 07:00:00 UTC"),
        ("minutely UTC", "*-*-* *:*:00 UTC"),
        ("hourly UTC", "*-*-* *:00:00 UTC"),
        ("DAILY UTC", "*-*-* 00:00:00 UTC"),
        ("weekly Europe/Warsaw", "Mon *-*-* 00:00:00 Europe/Warsaw"),
        ("monthly UTC", "*-*-01 00:00:00 UTC"),
        ("yearly UTC", "*-01-01 00:00:00 UTC"),
        ("annually UTC", "*-01-01 00:00:00 UTC"),
        ("semiannually UTC", "*-01,07-01 00:00:00 UTC"),
        ("12-24 18:00 Europe/Warsaw", "*-12-24 18:00:00 Europe/Warsaw"),
        ("1-1 UTC", "*-01-01 00:00:00 UTC"),
        ("2027-1-1 UTC", "2027-01-01 00:00:00 UTC"),
        ("27-12-24 UTC", "2027-12-24 00:00:00 UTC"),
        ("05/5-01-01 UTC", "2005/5-01-01 00:00:00 UTC"),
        ("2027..2029/2-*-* UTC", "2027..2029/2-*-* 00:00:00 UTC"),
        ("*:*:0/1 UTC", "*-*-* *:*:* UTC"),
        ("*:00/1 UTC", "*-*-* *:00/1:00 UTC"),
        ("*:0..59/1 UTC", "*-*-* *:00..59:00 UTC"),
        ("*:00..59/15 UTC", "*-*-* *:00..45/15:00 UTC"),
        ("*:50..55/10 UTC", "*-*-* *:50:00 UTC"),
        ("*:50..70/30 UTC", "*-*-* *:50:00 UTC"),
        ("*:5..5 UTC", "*-*-* *:05:00 UTC"),
        ("1,1,3,2:00 UTC", "*-*-* 01,02,03:00:00 UTC"),
        ("1..3,2,1..3/1,1..3/2:00 UTC", "*-*-* 01..03,01..03/2,02:00:00 UTC"),
        ("0..23/2:00 UTC", "*-*-* 00..22/2:00:00 UTC"),
        ("*-*-* 07:00,19:30 UTC", "*-*-* 07:00,19:30 UTC"),
        ("*:*:0..59/59 UTC", "*-*-* *:*:00..59/59 UTC"),
        ("2199-12-31 UTC", "2199-12-31 00:00:00 UTC"),
        ("07:00 Etc/UTC", "*-*-* 07:00:00 Etc/UTC"),
    ],
)
def test_oncalendar_normalized_matches_systemd(text: str, normalized: str) -> None:
    """Every form reads as systemd reads it and prints its normalized form."""
    event = parse_calendar(text)

    assert event.normalized() == normalized


def test_oncalendar_parse_calendar_gives_the_values_of_each_component() -> None:
    """Omitted parts are any day at 00:00:00; lists, ranges and steps expand."""
    event = parse_calendar(" Mon..Fri  *-1,7-01..07  8..17:00/15 Europe/Warsaw")

    assert event == CalendarEvent(
        expression="Mon..Fri *-1,7-01..07 8..17:00/15 Europe/Warsaw",
        zone="Europe/Warsaw",
        weekdays=frozenset({0, 1, 2, 3, 4}),
        years=None,
        months=frozenset({1, 7}),
        days=frozenset(range(1, 8)),
        hours=tuple(range(8, 18)),
        minutes=(0, 15, 30, 45),
        seconds=(0,),
    )
    assert parse_calendar("Sun UTC") == CalendarEvent(
        expression="Sun UTC",
        zone="UTC",
        weekdays=frozenset({6}),
        years=None,
        months=None,
        days=None,
        hours=(0,),
        minutes=(0,),
        seconds=(0,),
    )


def test_oncalendar_parse_calendar_reads_a_past_year_without_a_next_elapse() -> None:
    """A date that has passed is valid: it only has no further run."""
    event = parse_calendar("2020-01-01 UTC")

    assert event.next_after(BASE) is None
    assert event.last_until(BASE) == _at("2020-01-01 00:00:00")


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("", "calendar.empty"),
        ("   ", "calendar.empty"),
        ("07:00", "calendar.zone_missing"),
        ("daily", "calendar.zone_missing"),
        ("Mon..Fri", "calendar.zone_missing"),
        ("07:00 Europe/Warsw", "calendar.zone_unknown"),
        ("07:00 europe/warsaw", "calendar.zone_unknown"),
        ("07:00 ../etc/passwd", "calendar.zone_unknown"),
        ("Europe/Warsaw", "calendar.zone_only"),
        ("*-*~01 UTC", "calendar.last_days"),
        ("*-02~03 UTC", "calendar.last_days"),
        ("*:*:59.5 UTC", "calendar.fraction"),
        ("*:*:1.000000 UTC", "calendar.fraction"),
        ("*/2:00 UTC", "calendar.star_step"),
        ("*:*:*/5 UTC", "calendar.star_step"),
        ("7 UTC", "calendar.unreadable"),
        ("07: UTC", "calendar.unreadable"),
        ("07:00:00:00 UTC", "calendar.unreadable"),
        ("*,5:00 UTC", "calendar.unreadable"),
        ("+5:00 UTC", "calendar.unreadable"),
        ("*-*-*-* UTC", "calendar.unreadable"),
        ("07:00 UTC Europe/Warsaw", "calendar.unreadable"),
        ("Mon,,Tue UTC", "calendar.unreadable"),
        ("Mon..Tue..Wed UTC", "calendar.unreadable"),
        ("Mond 07:00 UTC", "calendar.weekday_unknown"),
        ("24:00 UTC", "calendar.out_of_range"),
        ("*:60 UTC", "calendar.out_of_range"),
        ("*:*:60 UTC", "calendar.out_of_range"),
        ("*-13-01 UTC", "calendar.out_of_range"),
        ("*-*-0 UTC", "calendar.out_of_range"),
        ("*-*-32 UTC", "calendar.out_of_range"),
        ("1969-01-01 UTC", "calendar.out_of_range"),
        ("2200-01-01 UTC", "calendar.out_of_range"),
        ("10..24:00 UTC", "calendar.out_of_range"),
        ("*:50..70/5 UTC", "calendar.out_of_range"),
        ("5..3:00 UTC", "calendar.range_reversed"),
        ("Fri..Mon UTC", "calendar.range_reversed"),
        ("0/0:00 UTC", "calendar.step_zero"),
        ("*:50/10 UTC", "calendar.step_too_long"),
        ("*:0/60 UTC", "calendar.step_too_long"),
        ("*-*-01/31 UTC", "calendar.step_too_long"),
        ("*-02-30 UTC", "calendar.never"),
        ("*-04-31 UTC", "calendar.never"),
        ("2027-02-29 UTC", "calendar.never"),
        ("Mon 2027-03-02 UTC", "calendar.never"),
        ("2027-03-28 02:*:* Europe/Warsaw", "calendar.never"),
    ],
)
def test_oncalendar_parse_calendar_refuses_with_its_own_message(
    text: str, key: str
) -> None:
    """Each refusal names the expression and its reason in a catalog message."""
    with pytest.raises(CalendarError) as caught:
        parse_calendar(text)

    refusal = caught.value.args[0]
    assert isinstance(refusal, Message)
    assert refusal.key == key
    assert str(caught.value) == refusal


def test_oncalendar_parse_calendar_refusal_names_value_and_range() -> None:
    """An out-of-range value says which field, which value and the bounds."""
    with pytest.raises(CalendarError) as caught:
        parse_calendar("*-13-01 Europe/Warsaw")

    refusal = caught.value.args[0]
    assert isinstance(refusal, Message)
    assert refusal.localized("pl") == (
        "Miesiąc 13 w harmonogramie „*-13-01 Europe/Warsaw” wykracza poza zakres 1–12."
    )


@pytest.mark.parametrize(
    ("text", "base", "expected"),
    [
        (
            "*-*-* 00:30 Europe/Warsaw",
            "2026-12-12 12:00:00",
            ["2026-12-12 23:30:00", "2026-12-13 23:30:00"],
        ),
        (
            "Sat *-*-* 07:00 Europe/Warsaw",
            "2026-12-12 12:00:00",
            ["2026-12-19 06:00:00", "2026-12-26 06:00:00"],
        ),
        (
            "*-*-04 06:00 Europe/Warsaw",
            "2026-12-12 12:00:00",
            ["2027-01-04 05:00:00", "2027-02-04 05:00:00", "2027-03-04 05:00:00"]
            + ["2027-04-04 04:00:00"],
        ),
        (
            "*:15 UTC",
            "2026-12-12 12:15:00",
            ["2026-12-12 13:15:00", "2026-12-12 14:15:00"],
        ),
        (
            "*:0/15 UTC",
            "2026-12-12 12:15:00",
            ["2026-12-12 12:30:00", "2026-12-12 12:45:00", "2026-12-12 13:00:00"],
        ),
        (
            "Mon..Fri 22:00 Europe/Warsaw",
            "2026-12-12 12:00:00",
            ["2026-12-14 21:00:00", "2026-12-15 21:00:00", "2026-12-16 21:00:00"],
        ),
        (
            "quarterly Europe/Warsaw",
            "2026-12-12 12:00:00",
            ["2026-12-31 23:00:00", "2027-03-31 22:00:00", "2027-06-30 22:00:00"],
        ),
        (
            "2027..2028-*-01 05:00 UTC",
            "2028-11-15 00:00:00",
            ["2028-12-01 05:00:00"],
        ),
        (
            "Mon *-02-29 UTC",
            "2026-12-12 12:00:00",
            ["2044-02-29 00:00:00", "2072-02-29 00:00:00", "2112-02-29 00:00:00"],
        ),
        (
            "Fri *-*-13 UTC",
            "2026-12-12 12:00:00",
            ["2027-08-13 00:00:00", "2028-10-13 00:00:00"],
        ),
        (
            "*:*:* UTC",
            "2026-12-12 12:00:00.5",
            ["2026-12-12 12:00:01", "2026-12-12 12:00:02"],
        ),
        (
            "*-*-31 23:59:59 Europe/Warsaw",
            "2026-12-12 12:00:00",
            ["2026-12-31 22:59:59", "2027-01-31 22:59:59", "2027-03-31 21:59:59"],
        ),
        # The spring gap: 02:30 of 28 March 2027 does not exist and is skipped.
        (
            "*-*-* 02:30:00 Europe/Warsaw",
            "2027-03-27 12:00:00",
            ["2027-03-29 00:30:00", "2027-03-30 00:30:00", "2027-03-31 00:30:00"],
        ),
        # The autumn hour: 02:30 of 31 October 2027 elapses at its first pass.
        (
            "*-*-* 02:30:00 Europe/Warsaw",
            "2027-10-30 12:00:00",
            ["2027-10-31 00:30:00", "2027-11-01 01:30:00", "2027-11-02 01:30:00"],
        ),
        (
            "*-*-* 02:30:00 Europe/Warsaw",
            "2027-10-31 00:45:00",
            ["2027-11-01 01:30:00"],
        ),
        (
            "*:30 Europe/Warsaw",
            "2027-03-28 00:00:00",
            ["2027-03-28 00:30:00", "2027-03-28 01:30:00", "2027-03-28 02:30:00"],
        ),
        (
            "*:0/15 Europe/Warsaw",
            "2027-10-31 00:40:00",
            ["2027-10-31 00:45:00", "2027-10-31 02:00:00", "2027-10-31 02:15:00"],
        ),
        (
            "*-*-* 02:45 Australia/Lord_Howe",
            "2027-04-03 00:00:00",
            ["2027-04-03 16:15:00", "2027-04-04 16:15:00"],
        ),
        # Samoa skipped 30 December 2011 entirely.
        (
            "*-12-30 12:00 Pacific/Apia",
            "2011-12-01 00:00:00",
            ["2012-12-29 22:00:00", "2013-12-29 22:00:00"],
        ),
    ],
)
def test_oncalendar_next_after_matches_systemd(
    text: str, base: str, expected: list[str]
) -> None:
    """The elapses after a moment are those systemd computes."""
    event = parse_calendar(text)

    assert _elapses(event, _at(base), len(expected)) == expected


def test_oncalendar_next_after_is_exclusive_and_last_until_inclusive() -> None:
    """A moment that is an elapse is not the next one but is the last one."""
    event = parse_calendar("*-*-04 06:00 Europe/Warsaw")
    elapse = _at("2027-01-04 05:00:00")

    assert event.next_after(elapse) == _at("2027-02-04 05:00:00")
    assert event.last_until(elapse) == elapse
    assert event.last_until(elapse - timedelta(microseconds=1)) == _at(
        "2026-12-04 05:00:00"
    )
    assert event.next_after(elapse - timedelta(microseconds=1)) == elapse


@pytest.mark.parametrize(
    ("text", "moment", "expected"),
    [
        ("*-*-* 00:30 Europe/Warsaw", "2026-12-12 12:00:00", "2026-12-11 23:30:00"),
        ("Mon..Fri 22:00 Europe/Warsaw", "2026-12-14 20:59:59", "2026-12-11 21:00:00"),
        ("*:0/15 UTC", "2026-12-12 12:14:59", "2026-12-12 12:00:00"),
        ("quarterly UTC", "2026-12-12 12:00:00", "2026-10-01 00:00:00"),
        ("Mon *-02-29 UTC", "2026-12-12 12:00:00", "2016-02-29 00:00:00"),
        # The gap is skipped and the repeated hour counts once, at its first pass.
        ("*-*-* 02:30 Europe/Warsaw", "2027-03-28 12:00:00", "2027-03-27 01:30:00"),
        ("*-*-* 02:30 Europe/Warsaw", "2027-10-31 01:15:00", "2027-10-31 00:30:00"),
        ("*-*-* 02:30 Europe/Warsaw", "2027-10-31 00:29:59", "2027-10-30 00:30:00"),
    ],
)
def test_oncalendar_last_until_finds_the_latest_elapse(
    text: str, moment: str, expected: str
) -> None:
    """The last elapse at or before a moment, in the event's zone."""
    event = parse_calendar(text)

    assert event.last_until(_at(moment)) == _at(expected)


def test_oncalendar_next_after_in_the_second_pass_waits_for_the_next_day() -> None:
    """In the repeated hour, after its first 02:30, the next is the next day."""
    event = parse_calendar("*-*-* 02:30 Europe/Warsaw")

    found = event.next_after(_at("2027-10-31 01:15:00"))

    assert found == _at("2027-11-01 01:30:00")


def test_oncalendar_elapses_are_aware_utc_whatever_the_moment_zone() -> None:
    """A moment in any zone gives an aware UTC elapse; a naive one is refused."""
    event = parse_calendar("daily Europe/Warsaw")
    warsaw = datetime(2026, 12, 12, 12, 0, tzinfo=timezone(timedelta(hours=1)))

    found = event.next_after(warsaw)

    assert found == _at("2026-12-12 23:00:00")
    assert found is not None and found.tzinfo is UTC
    with pytest.raises(ValueError):
        event.next_after(datetime(2026, 12, 12, 12, 0))
    with pytest.raises(ValueError):
        event.last_until(datetime(2026, 12, 12, 12, 0))


def test_oncalendar_elapses_outside_the_years_of_systemd_are_none() -> None:
    """No elapse lies before 1970 or after 2199."""
    event = parse_calendar("daily UTC")

    assert event.next_after(datetime(2199, 12, 31, 0, 0, tzinfo=UTC)) is None
    assert event.last_until(datetime(1969, 12, 31, 0, 0, tzinfo=UTC)) is None
    assert event.next_after(datetime(1, 1, 1, tzinfo=UTC)) == _at("1970-01-01")
    assert event.last_until(datetime(9999, 1, 1, tzinfo=UTC)) == _at("2199-12-31")


@pytest.mark.parametrize(
    ("text", "english", "polish"),
    [
        (
            "*-*-* 00:30 Europe/Warsaw",
            "every day at 00:30 (Polish time)",
            "codziennie o 00:30 (czas polski)",
        ),
        (
            "*-*-* 06,18:00 UTC",
            "every day at 06:00 and 18:00 (UTC)",
            "codziennie o 06:00 i 18:00 (UTC)",
        ),
        (
            "Sat 07:00 Europe/Warsaw",
            "on Saturdays at 07:00 (Polish time)",
            "w soboty o 07:00 (czas polski)",
        ),
        (
            "Tue,Thu 06:00 Europe/London",
            "on Tuesdays and Thursdays at 06:00 (Europe/London)",
            "we wtorki i czwartki o 06:00 (Europe/London)",
        ),
        (
            "Mon..Fri 22:00 UTC",
            "Monday to Friday at 22:00 (UTC)",
            "od poniedziałku do piątku o 22:00 (UTC)",
        ),
        (
            "Mon..Wed,Fri 07:00 UTC",
            "Monday to Wednesday and on Fridays at 07:00 (UTC)",
            "od poniedziałku do środy i w piątki o 07:00 (UTC)",
        ),
        (
            "*-*-04 06:00 Europe/Warsaw",
            "on day 4 of every month at 06:00 (Polish time)",
            "4. dnia każdego miesiąca o 06:00 (czas polski)",
        ),
        (
            "12-24 18:00 Europe/Warsaw",
            "on 24 December at 18:00 (Polish time)",
            "24 grudnia o 18:00 (czas polski)",
        ),
        (
            "quarterly UTC",
            "on 1 January, April, July and October at 00:00 (UTC)",
            "1 stycznia, kwietnia, lipca i października o 00:00 (UTC)",
        ),
        (
            "*-09,10-* 05:00 UTC",
            "every day in September and October at 05:00 (UTC)",
            "codziennie we wrześniu i październiku o 05:00 (UTC)",
        ),
        (
            "2027-*-01..07 05:00 UTC",
            "on days 1–7 of every month in 2027 at 05:00 (UTC)",
            "w dniach 1–7 każdego miesiąca w roku 2027 o 05:00 (UTC)",
        ),
        ("*:15 UTC", "every hour at :15 (UTC)", "co godzinę o :15 (UTC)"),
        ("hourly UTC", "every hour (UTC)", "co godzinę (UTC)"),
        ("*:0/15 UTC", "every 15 minutes (UTC)", "co 15 minut (UTC)"),
        ("*:0/2 UTC", "every 2 minutes (UTC)", "co 2 minuty (UTC)"),
        ("minutely UTC", "every minute (UTC)", "co minutę (UTC)"),
        ("0/2:00 UTC", "every 2 hours (UTC)", "co 2 godziny (UTC)"),
        ("0/3:30 UTC", "every 3 hours at :30 (UTC)", "co 3 godziny o :30 (UTC)"),
        ("*:*:0/5 UTC", "every 5 seconds (UTC)", "co 5 sekund (UTC)"),
        (
            "Mon..Fri 08..17:00/15 Europe/Warsaw",
            "Monday to Friday every 15 minutes from 08:00 to 17:45 (Polish time)",
            "od poniedziałku do piątku co 15 minut od 08:00 do 17:45 (czas polski)",
        ),
        (
            "08..16:00 UTC",
            "every hour from 08:00 to 16:00 (UTC)",
            "co godzinę od 08:00 do 16:00 (UTC)",
        ),
        (
            "*-*-* 07:00:30 UTC",
            "every day at 07:00:30 (UTC)",
            "codziennie o 07:00:30 (UTC)",
        ),
        (
            "*-*-* 1,5,9,13,17:0,30 UTC",
            "every day at hours 01, 05, …, 17, minutes 00 and 30 (UTC)",
            "codziennie w godzinach 01, 05, …, 17, w minutach 00 i 30 (UTC)",
        ),
    ],
)
def test_oncalendar_describe_calendar_in_both_languages(
    text: str, english: str, polish: str
) -> None:
    """Short words for people, in the language asked for."""
    event = parse_calendar(text)

    assert describe_calendar(event, "en") == english
    assert describe_calendar(event, "pl") == polish


def test_oncalendar_describe_calendar_follows_the_language_of_the_context() -> None:
    """Without a language the context decides, and the text stays translatable."""
    event = parse_calendar("Sat 07:00 Europe/Warsaw")

    with language("pl"):
        text = describe_calendar(event)

    assert text == "w soboty o 07:00 (czas polski)"
    assert isinstance(text, Message)
    assert text.localized("en") == "on Saturdays at 07:00 (Polish time)"
