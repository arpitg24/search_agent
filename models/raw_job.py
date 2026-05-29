from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class RawJob:
    source: str
    external_id: str
    company: str
    title: str
    location: str
    url: str
    raw_description: str
    posted_at: Optional[str]
    fetched_at: datetime
