"""Local-only availability boundary. Unknown availability is an error, never an empty result."""

from datetime import datetime, timedelta

from bs4 import BeautifulSoup

from app.booking_rules import Slot, local


class AvailabilityUnknown(Exception):
    pass


class MockAvailability:
    def __init__(self):
        self.weeks = {}
        self.reads = 0

    def observe(self, week):
        self.reads += 1
        if week not in self.weeks:
            raise AvailabilityUnknown("No fixture observation")
        return self.weeks[week]


def parse_fixture(html: str, *, expected_day=None) -> tuple[Slot, ...]:
    """Offline normalized field/time attributes around the POC reserve/noreserve classes."""
    soup = BeautifulSoup(html, "html.parser")
    windows = []
    for i in range(1, 5):
        field = f"POLO {i}"
        tables = soup.select(f'[data-field="{field}"]')
        if len(tables) != 1:
            raise AvailabilityUnknown("Missing or duplicate field")
        cells = tables[0].find_all("td")
        if not cells:
            raise AvailabilityUnknown("Missing cells")
        if expected_day and len(cells) != 24:
            raise AvailabilityUnknown("Incomplete search window")
        previous = None
        for cell in cells:
            try:
                start = local(datetime.fromisoformat(str(cell["data-start"])))
            except (ValueError, KeyError) as e:
                raise AvailabilityUnknown("Invalid cell time") from e
            if (
                start.minute % 15
                or start.second
                or start.microsecond
                or (previous and start != previous + timedelta(minutes=15))
            ):
                raise AvailabilityUnknown("Discontinuous cell grid")
            if expected_day and (
                start.date() != expected_day
                or (previous is None and (start.hour, start.minute) != (12, 0))
            ):
                raise AvailabilityUnknown("Unexpected day or search window")
            previous = start
            classes = set(cell.get_attribute_list("class")) & {"reserve", "noreserve"}
            if len(classes) != 1:
                raise AvailabilityUnknown("Unknown cell status")
            if "noreserve" in classes:
                if windows and windows[-1].field == field and windows[-1].end == start:
                    old = windows.pop()
                    windows.append(Slot(field, old.start, old.minutes + 15))
                else:
                    windows.append(Slot(field, start, 15))
    return tuple(windows)


class OfflineAvailability:
    """Re-read both local day files on every observation, including contact revalidation."""

    def __init__(self, directory):
        self.directory = directory

    def observe(self, week):
        windows = []
        for day in (week, week + timedelta(days=1)):
            try:
                html = (self.directory / (day.isoformat() + ".html")).read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                raise AvailabilityUnknown("Offline day unavailable") from exc
            windows.extend(parse_fixture(html, expected_day=day))
        return tuple(windows)
