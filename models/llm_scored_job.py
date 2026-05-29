from dataclasses import dataclass

from models.embedded_job import EmbeddedJob


@dataclass
class LLMScoredJob:

    embedded_job: EmbeddedJob

    llm_score: float

    llm_reasoning: str

    final_score: float
