import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from embeddings.embedding_service import (
    EmbeddingService,
)
from models.embedded_job import EmbeddedJob
from models.scored_job import ScoredJob


class SimilarityEngine:

    def __init__(self):

        self.embedding_service = EmbeddingService()

    # BUILD JOB TEXT    
    def _build_job_text(self, job: ScoredJob) -> str:

        normalized_job = job.normalized_job

        return f"""
        Title: {normalized_job.title}
        Category: {normalized_job.category}
        Seniority: {normalized_job.seniority}
        Skills:
        {' '.join(normalized_job.skills)}
        Description:
        {normalized_job.description}
        """

    
    # COMPUTE SIMILARITY
    def compute_similarity(
        self, candidate_embedding: np.ndarray, scored_job: ScoredJob
    ) -> EmbeddedJob:

        job_text = self._build_job_text(scored_job)
        job_embedding = self.embedding_service.generate_embedding(job_text)
        similarity = cosine_similarity([candidate_embedding], [job_embedding])[0][0]

        # FINAL SCORE COMBINATION
        deterministic_score = scored_job.score
        semantic_score = similarity * 100
        final_score = 0.3 * deterministic_score + 0.7 * semantic_score

        return EmbeddedJob(
            scored_job=scored_job,
            embedding=job_embedding,
            similarity_score=similarity,
            final_score=final_score,
        )
