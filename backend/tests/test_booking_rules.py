from datetime import date, datetime, time, timedelta

import pytest

from app.availability import AvailabilityUnknown, parse_fixture
from app.booking_rules import BANGKOK, Action, Slot, band, deadlines, decide, ranked, week_at

WEEK = date(2027, 1, 9)
START = datetime.combine(WEEK, time(13), BANGKOK)
REVIEW, CUTOFF = deadlines(WEEK)


def run(now, count, booking=None, **kwargs):
    return decide(
        week=WEEK,
        now=now,
        count=count,
        booking=booking,
        status="BOOKED" if booking else "SEARCHING",
        **kwargs,
    )


@pytest.mark.parametrize(
    "minutes,two,three",
    [
        (30, 0, 0),
        (60, 60, 0),
        (75, 60, 0),
        (90, 90, 90),
        (120, 90, 120),
        (145, 90, 120),
        (150, 90, 150),
        (180, 90, 150),
        (210, 90, 150),
    ],
)
def test_duration_matrix(minutes, two, three):
    for target, expected in [(90, two), (150, three)]:
        picks = ranked([Slot("POLO 1", START, minutes)], WEEK, REVIEW, target, 30, time(13))
        assert (picks[0].minutes if picks else 0) == expected


@pytest.mark.parametrize("n", [0, 10, 11, 12, 17, 18, 20, 21])
def test_booking_phase(n):
    windows = (Slot("POLO 1", START, 150),)
    assert run(REVIEW - timedelta(seconds=1), n, windows=windows).action == Action.BOOK
    for now in (REVIEW, CUTOFF - timedelta(seconds=1), CUTOFF):
        expected = Action.WAIT if n < 12 else Action.REVIEW if n < 18 else Action.BOOK
        assert run(now, n, windows=windows).action == expected
    assert run(START - timedelta(hours=1), n, windows=windows).action == (
        Action.REVIEW if n >= 12 else Action.WAIT
    )
    assert all(slot.start > START for slot in run(START, 21, windows=windows).slots)
    assert run(START + timedelta(hours=3), 21, windows=windows).action == Action.WAIT


def test_priority_and_optimization():
    sat = Slot("POLO 1", START, 90)
    sun = Slot("POLO 2", START + timedelta(days=1), 150)
    full = Slot("POLO 3", START, 150)
    assert run(REVIEW, 19, windows=(sat, sun)).slots == (sun,)
    assert run(REVIEW, 19, windows=(sat, sun, full)).slots == (full,)
    assert run(REVIEW, 19, windows=(full, Slot("POLO 4", START, 150))).action == Action.SELECT_SLOT
    assert run(REVIEW, 19, sat, windows=(sun,)).reason == "cross_day"
    assert run(REVIEW, 19, sat, windows=(sun, Slot(sat.field, sat.end, 60))).action == Action.EXTEND
    assert run(REVIEW, 15, sat).reason == "aligned"
    assert run(REVIEW, 15, full).reason == "reduce_or_keep"
    assert run(REVIEW, 16, full, keep=True).reason == "admin_keep"
    assert run(REVIEW, 11, full, keep=True, critical=True).action == Action.CANCEL
    assert run(CUTOFF, 11, full, critical=True).reason == "missed_cutoff"
    assert run(REVIEW, 11, full).reason == "insufficient_count"
    assert band(15) == band(16) != band(18)
    assert week_at(START + timedelta(hours=19)) == WEEK
    assert week_at(START + timedelta(hours=20)) == WEEK + timedelta(days=7)


def test_offline_html_unknown_and_fragmented():
    html = "".join(
        f'<table data-field="POLO {i}"><tr>'
        + "".join(
            f'<td data-start="{(START + timedelta(minutes=n * 15)).isoformat()}" class="{c}"></td>'
            for n, c in enumerate(["noreserve", "noreserve", "reserve", "noreserve"])
        )
        + "</tr></table>"
        for i in range(1, 5)
    )
    assert [w.minutes for w in parse_fixture(html)] == [30, 15] * 4
    for bad in (html.replace("reserve", "unknown"), html.replace("POLO 4", "POLO 5"), "broken"):
        with pytest.raises(AvailabilityUnknown):
            parse_fixture(bad)


def test_fixture_provider_reads_again_and_rejects_partial_grid(tmp_path):
    from app.availability import OfflineAvailability

    provider = OfflineAvailability(tmp_path)
    with pytest.raises(AvailabilityUnknown):
        provider.observe(WEEK)
    for day in (WEEK, WEEK + timedelta(days=1)):
        start = datetime.combine(day, time(12), BANGKOK)
        html = "".join(
            f'<table data-field="POLO {i}"><tr>'
            + "".join(
                f'<td data-start="{(start + timedelta(minutes=15 * n)).isoformat()}" '
                'class="noreserve"></td>'
                for n in range(24)
            )
            + "</tr></table>"
            for i in range(1, 5)
        )
        (tmp_path / (day.isoformat() + ".html")).write_text(html)
    assert len(provider.observe(WEEK)) == 8
    path = tmp_path / (WEEK.isoformat() + ".html")
    path.write_text(path.read_text().replace("noreserve", "reserve"))
    assert len(provider.observe(WEEK)) == 4
    path.write_text("<table></table>")
    with pytest.raises(AvailabilityUnknown):
        provider.observe(WEEK)


def test_confirmed_ranking_and_weekend_window():
    from app.config import Settings

    settings = Settings()
    assert settings.target_start == time(13) and settings.lead_minutes == 0
    before = REVIEW - timedelta(seconds=1)
    sat = Slot("POLO 1", START - timedelta(minutes=45), 150)
    sun = Slot("POLO 2", START + timedelta(days=1), 150)
    assert run(before, 0, windows=(sat, sun)).slots == (sat,)
    short = Slot(sat.field, sat.start, 120)
    assert run(before, 0, windows=(short, sun)).slots == (sun,)
    near = Slot("POLO 2", START + timedelta(minutes=15), 150)
    tied = Slot("POLO 3", START - timedelta(minutes=15), 150)
    decision = run(before, 0, windows=(sat, near, tied))
    assert decision.action == Action.SELECT_SLOT and set(decision.slots) == {near, tied}
    wide = Slot("POLO 4", START - timedelta(hours=2), 480)
    assert run(before, 0, windows=(wide,)).slots == (Slot(wide.field, START, 150),)
    for offset in (-2, 5):
        outside = Slot(sat.field, START + timedelta(hours=offset), 60)
        assert not run(before, 0, windows=(outside,)).slots


def test_post_booking_insufficient_and_independent_deadline():
    slot = Slot("POLO 1", START, 150)
    for count in (0, 11):
        assert run(REVIEW - timedelta(seconds=1), count, slot).action == Action.WAIT
        assert run(REVIEW, count, slot).action == Action.REVIEW
        assert run(REVIEW, count, slot, critical=True, keep=True).action == Action.CANCEL
        assert (
            run(CUTOFF - timedelta(seconds=1), count, slot, critical=True).action == Action.CANCEL
        )
        assert run(CUTOFF, count, slot, critical=True).reason == "missed_cutoff"
