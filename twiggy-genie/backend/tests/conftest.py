"""Pin the opening-hours clock to lunchtime so tests give the same result at any hour."""
from datetime import datetime
from zoneinfo import ZoneInfo
import app.main as main

_open_now = main.open_now

def _open_at_noon(restaurant, now=None):
    return _open_now(restaurant, now or datetime(2027, 1, 15, 12, 0, tzinfo=ZoneInfo('Asia/Kolkata')))

main.open_now = _open_at_noon
