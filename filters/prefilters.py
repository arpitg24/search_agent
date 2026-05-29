import re
from datetime import datetime, timedelta
from typing import Optional

from config.settings import (
    ALLOWED_LOCATIONS,
    INCLUDE_TITLE_KEYWORDS,
    EXCLUDE_TITLE_KEYWORDS,
    JOB_POSTING_DAYS_THRESHOLD,
)


# =========================================================
# NORMALIZATION
# =========================================================


def normalize_text(text: str) -> str:

    if not text:
        return ""

    return text.strip().lower().replace("-", " ").replace("/", " ").replace(",", " ")


# =========================================================
# LOCATION FILTER
# =========================================================

# Explicitly blocked locations (US cities that contain "india" in name)
BLOCKED_LOCATIONS = [
    "indianapolis",
    "west indiana",
    "south indiana",
    "north indiana",
]

LOCATION_ALIASES = {
    "bangalore": ["bangalore", "bengaluru", "bangalore urban", "karnataka"],
    "india": ["india", "remote india", "india remote"],
    "mumbai": ["mumbai", "maharashtra"],
    "pune": ["pune"],
    "hyderabad": ["hyderabad", "telangana"],
    "gurgaon": ["gurgaon", "gurugram", "haryana"],
    "chennai": ["chennai", "tamil nadu"],
    "noida": ["noida", "delhi ncr", "new delhi"],
    "delhi": ["delhi", "new delhi"],
}


def is_valid_location(location: str) -> bool:

    location = normalize_text(location)

    if not location:
        return True

    # First check if location is explicitly blocked
    for blocked in BLOCKED_LOCATIONS:
        if blocked in location:
            return False

    # Then check if it matches allowed locations
    for city, aliases in LOCATION_ALIASES.items():

        for alias in aliases:

            # Use word boundary matching to avoid false positives like "Indianapolis"
            # Check if the alias appears as a whole word or at start/end
            pattern = rf"\b{alias}\b"
            if re.search(pattern, location):
                return True

    return False


# backward compatibility
def passes_location_filter(location: str) -> bool:

    return is_valid_location(location)


# =========================================================
# TITLE FILTER
# =========================================================


def is_valid_title(title: str) -> bool:

    title = normalize_text(title)

    if not title:
        return False

    has_included_keyword = any(keyword in title for keyword in INCLUDE_TITLE_KEYWORDS)

    has_excluded_keyword = any(keyword in title for keyword in EXCLUDE_TITLE_KEYWORDS)

    return has_included_keyword and not has_excluded_keyword


# backward compatibility
def passes_title_filter(title: str) -> bool:

    return is_valid_title(title)


# backward compatibility
def passes_role_filter(title: str) -> bool:

    return is_valid_title(title)


# =========================================================
# DATE FILTER
# =========================================================


def is_recent_job(posted_at: Optional[datetime]) -> bool:

    if posted_at is None:
        return True

    threshold_date = datetime.utcnow() - timedelta(days=JOB_POSTING_DAYS_THRESHOLD)

    return posted_at >= threshold_date


# backward compatibility
def passes_date_filter(posted_at: Optional[datetime]) -> bool:

    return is_recent_job(posted_at)


# =========================================================
# COMBINED FILTER
# =========================================================


def passes_prefilters(title: str, location: str, posted_at: Optional[datetime]) -> bool:

    return (
        is_valid_title(title)
        and is_valid_location(location)
        and is_recent_job(posted_at)
    )
