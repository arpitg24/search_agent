from models.normalized_job import NormalizedJob
from models.scored_job import ScoredJob


class DeterministicScorer:

    # MAIN ENTRYPOINT
    def score(self, job: NormalizedJob) -> ScoredJob:

        score = 0
        reasons = []
        rejection_reasons = []
        accepted = True

        # CATEGORY SCORING

        category_scores = {
            "backend": 30,
            "platform": 20,
            "ai_ml": 25,
            "data": 20,
        }

        if job.category in category_scores:

            category_score = category_scores[job.category]
            score += category_score
            reasons.append(f"{job.category} role match (+{category_score})")
        else:
            accepted = False
            rejection_reasons.append("Irrelevant job category")

        # SENIORITY FILTER

        rejected_seniority = [
            "staff",
            "principal",
            "director",
        ]

        if job.seniority in rejected_seniority:
            accepted = False
            rejection_reasons.append(
                f"Rejected seniority: {job.seniority}"
            )

        seniority_scores = {
            "junior": 5,
            "mid": 15,
            "senior": 20,
        }

        if job.seniority in seniority_scores:

            seniority_score = seniority_scores[job.seniority]
            score += seniority_score
            reasons.append(
                f"{job.seniority} level match "
                f"(+{seniority_score})"
            )

        # SKILL SCORING

        preferred_skills = {
            "python": 10,
            "microservices": 10,
            "distributed systems": 15,
            "redis": 10,
            "aws": 10,
            "docker": 8,
            "kubernetes": 8,
            "llm": 15,
            "rag": 15,
            "fastapi": 8,
            "flask": 8,
            "spark": 10,
            "kafka": 10,
        }

        matched_skills = []

        for skill in job.skills:

            if skill in preferred_skills:
                skill_score = preferred_skills[skill]
                score += skill_score
                matched_skills.append(skill)

        if matched_skills:
            reasons.append("Skill matches: " + ", ".join(matched_skills))

        # REMOTE BONUS
        if job.remote:
            score += 15
            reasons.append("Remote-friendly role (+15)")

        # LOCATION BONUS
        preferred_locations = [
            "bangalore",
            "bengaluru",
            "mumbai",
            "pune",
        ]

        location = job.location.lower()

        if any(loc in location for loc in preferred_locations):
            score += 20
            reasons.append("Preferred tech hub location (+20)")

        # LOW SCORE REJECTION
        MINIMUM_SCORE = 40

        if score < MINIMUM_SCORE:
            accepted = False
            rejection_reasons.append(f"Low deterministic score ({score})")

        return ScoredJob(
            normalized_job=job,
            accepted=accepted,
            score=score,
            reasons=reasons,
            rejection_reasons=rejection_reasons,
        )
