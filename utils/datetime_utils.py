from datetime import datetime, timedelta, timezone

from config.settings import JOB_POSTING_DAYS_THRESHOLD


def parse_greenhouse_datetime(date_string: str):

    if not date_string:
        return None

    try:
        return datetime.fromisoformat(date_string.replace("Z", "+00:00"))

    except Exception:
        return None


def is_recent_job(date_string: str) -> bool:

    parsed_date = parse_greenhouse_datetime(date_string)

    if not parsed_date:
        return False

    cutoff = datetime.now(timezone.utc) - timedelta(days=JOB_POSTING_DAYS_THRESHOLD)

    return parsed_date >= cutoff
