from datetime import datetime, timedelta


LEVER_ALLOWED_LOCATION_KEYWORDS = [
    "india",
    "remote",
    "remote india",
    "india remote",
    "apac",
    "bangalore",
    "bengaluru",
    "pune",
    "mumbai",
    "hyderabad",
    "gurgaon",
    "gurugram",
    "noida",
    "delhi",
    "chennai",
]


LEVER_BLOCKED_LOCATION_KEYWORDS = [
    "paris",
    "london",
    "berlin",
    "munich",
    "amsterdam",
    "warsaw",
    "zurich",
    "new york",
    "palo alto",
    "san francisco",
    "tokyo",
    "sydney",
]


def normalize_text(text: str) -> str:

    if not text:
        return ""

    return text.strip().lower()


def is_valid_lever_location(location: str) -> bool:

    location = normalize_text(location)

    if not location:
        return True

    if any(blocked in location for blocked in LEVER_BLOCKED_LOCATION_KEYWORDS):
        return False

    return any(allowed in location for allowed in LEVER_ALLOWED_LOCATION_KEYWORDS)


def is_recent_lever_job(posted_at: datetime) -> bool:

    if posted_at is None:
        return True

    threshold = datetime.utcnow() - timedelta(days=7)

    return posted_at >= threshold
