from rapidfuzz.fuzz import ratio

from models.embedded_job import EmbeddedJob


class JobDeduplicator:

    # MAIN DEDUP FUNCTION    
    def deduplicate(self, jobs: list[EmbeddedJob]) -> list[EmbeddedJob]:

        unique_jobs = []
        for candidate_job in jobs:
            is_duplicate = False
            for existing_job in unique_jobs:
                if self._is_duplicate(candidate_job, existing_job):
                    is_duplicate = True
                    break

            if not is_duplicate:
                unique_jobs.append(candidate_job)

        return unique_jobs

    
    # DUPLICATE DETECTION
    def _is_duplicate(self, job_a: EmbeddedJob, job_b: EmbeddedJob) -> bool:

        a = job_a.scored_job.normalized_job
        b = job_b.scored_job.normalized_job

        # COMPANY CHECK
        if a.company.lower() != b.company.lower():
            return False

        # TITLE SIMILARITY
        title_similarity = ratio(a.normalized_title, b.normalized_title)

        if title_similarity >= 85:
            return True

        # SEMANTIC SIMILARITY
        semantic_gap = abs(job_a.similarity_score - job_b.similarity_score)

        if title_similarity >= 70 and semantic_gap <= 0.05:
            return True

        return False
