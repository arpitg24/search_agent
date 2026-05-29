from dataclasses import dataclass
from typing import List

from models.normalized_job import NormalizedJob


@dataclass
class ScoredJob:

    normalized_job: NormalizedJob

    accepted: bool

    score: int

    reasons: List[str]

    rejection_reasons: List[str]
