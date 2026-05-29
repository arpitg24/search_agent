from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional


@dataclass
class NormalizedJob:

    source: str
    external_id: str

    company: str
    title: str
    normalized_title: str

    location: str
    remote: bool

    description: str

    skills: List[str]

    category: str
    seniority: str

    url: str

    posted_at: Optional[str]
    fetched_at: datetime
