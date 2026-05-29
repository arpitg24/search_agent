from dataclasses import dataclass

import numpy as np

from models.scored_job import ScoredJob


@dataclass
class EmbeddedJob:

    scored_job: ScoredJob

    embedding: np.ndarray

    similarity_score: float

    final_score: float
