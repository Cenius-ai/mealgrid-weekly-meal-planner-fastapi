"""Week resolution: one helper used by both the grid and the shopping list.

The selected week is always derived server-side from `?week=` (any ISO date),
normalized to that week's Monday. An unparseable or out-of-range value falls
back to the current week and reports that it did so, so the two pages can never
disagree about which week is on screen.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

SLOTS: tuple[str, ...] = ("breakfast", "lunch", "dinner")
SLOT_LABELS: dict[str, str] = {"breakfast": "Breakfast", "lunch": "Lunch", "dinner": "Dinner"}
WEEKDAY_NAMES: tuple[str, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
MONTH_SHORT: tuple[str, ...] = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
_MONTH_FULL: tuple[str, ...] = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

MIN_YEAR = 2000
MAX_YEAR = 2100


@dataclass(frozen=True)
class WeekDay:
    day: date
    weekday: str
    short_weekday: str
    day_number: int
    month_short: str
    is_today: bool
    is_weekend: bool

    @property
    def iso(self) -> str:
        return self.day.isoformat()

    @property
    def day_month(self) -> str:
        return f"{self.day_number} {self.month_short}"

    @property
    def full_label(self) -> str:
        return f"{self.weekday} {self.day_number} {self.month_short}"


@dataclass(frozen=True)
class Week:
    monday: date
    days: tuple[WeekDay, ...]
    label: str
    is_current: bool

    @property
    def iso(self) -> str:
        return self.monday.isoformat()

    @property
    def end(self) -> date:
        return self.monday + timedelta(days=6)

    @property
    def previous_iso(self) -> str:
        return (self.monday - timedelta(days=7)).isoformat()

    @property
    def next_iso(self) -> str:
        return (self.monday + timedelta(days=7)).isoformat()

    @property
    def iso_week_number(self) -> int:
        return self.monday.isocalendar().week


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def current_monday(today: Optional[date] = None) -> date:
    return monday_of(today or date.today())


def _range_label(monday: date) -> str:
    end = monday + timedelta(days=6)
    if monday.month == end.month:
        return f"{monday.day}\u2013{end.day} {_MONTH_FULL[end.month - 1]} {end.year}"
    if monday.year == end.year:
        return (
            f"{monday.day} {_MONTH_FULL[monday.month - 1]} \u2013 "
            f"{end.day} {_MONTH_FULL[end.month - 1]} {end.year}"
        )
    return (
        f"{monday.day} {_MONTH_FULL[monday.month - 1]} {monday.year} \u2013 "
        f"{end.day} {_MONTH_FULL[end.month - 1]} {end.year}"
    )


def _week_day(day: date, reference: date) -> WeekDay:
    return WeekDay(
        day=day,
        weekday=WEEKDAY_NAMES[day.weekday()],
        short_weekday=WEEKDAY_NAMES[day.weekday()][:3],
        day_number=day.day,
        month_short=MONTH_SHORT[day.month - 1],
        is_today=day == reference,
        is_weekend=day.weekday() >= 5,
    )


def build_week(monday: date, today: Optional[date] = None) -> Week:
    reference = today or date.today()
    days = tuple(_week_day(monday + timedelta(days=offset), reference) for offset in range(7))
    return Week(
        monday=monday,
        days=days,
        label=_range_label(monday),
        is_current=monday == monday_of(reference),
    )


def resolve_week(raw: Optional[str], today: Optional[date] = None) -> tuple[Week, bool]:
    """Return (week, invalid_requested).

    `invalid_requested` is True when a `?week=` value was supplied but could not
    be used — the caller shows a short notice and keeps the current week.
    """
    reference = today or date.today()
    current = build_week(monday_of(reference), reference)
    if raw is None or not str(raw).strip():
        return current, False
    try:
        parsed = date.fromisoformat(str(raw).strip())
    except ValueError:
        return current, True
    if not (MIN_YEAR <= parsed.year <= MAX_YEAR):
        return current, True
    return build_week(monday_of(parsed), reference), False
