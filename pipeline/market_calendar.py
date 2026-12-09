"""NYSE full-day holidays - one list for every check that counts sessions.

watchdog.py kept this list by itself while health_check.py counted plain weekdays, so the
run after Thanksgiving 2026 failed with "priceSession 11-25 is 2 weekday(s) behind 11-27"
although no session was missing (2026-12-09). Add next year's dates here each December.
"""
HOLIDAYS = {
    2026: ["2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03",
           "2026-09-07", "2026-11-26", "2026-12-25"],
    2027: ["2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05",
           "2027-09-06", "2027-11-25", "2027-12-24"],
}


def known_year(d):
    return d.year in HOLIDAYS


def trading_day(d):
    """A weekday that is not a listed holiday. A year without a list counts weekdays only -
    callers that must not guess (watchdog.py) check known_year() first."""
    return d.weekday() < 5 and d.isoformat() not in HOLIDAYS.get(d.year, ())
