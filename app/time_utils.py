from datetime import datetime
from zoneinfo import ZoneInfo

from flask import current_app


def campus_now() -> datetime:
    timezone_name = current_app.config.get(
        "APP_TIMEZONE",
        "Asia/Dhaka",
    )
    return datetime.now(
        ZoneInfo(timezone_name)
    ).replace(tzinfo=None)
