import os
import json

from dotenv import load_dotenv
from openai import OpenAI

from models.embedded_job import EmbeddedJob
from models.llm_scored_job import LLMScoredJob


load_dotenv()


class LLMRelevanceScorer:

    def __init__(self):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    # BUILD PROMPT
    def _build_prompt(self, candidate_profile: str, embedded_job: EmbeddedJob) -> str:

        job = embedded_job.scored_job.normalized_job

        return f"""
You are an expert technical recruiter evaluating candidate-job fit.

Evaluate how well this candidate matches this role.

Focus on:
- backend engineering fit
- distributed systems alignment
- AI infrastructure relevance
- seniority alignment
- startup/product engineering fit
- realistic interview likelihood

Candidate Profile:
{candidate_profile}

Job Details:

Title:
{job.title}

Company:
{job.company}

Category:
{job.category}

Skills:
{job.skills}

Description:
{job.description[:4000]}

Return STRICT JSON:

{{
    "score": <0-100>,
    "reasoning": "<short explanation>"
}}
"""

    # SCORE JOB
    def score_job(
        self, candidate_profile: str, embedded_job: EmbeddedJob
    ) -> LLMScoredJob:

        prompt = self._build_prompt(candidate_profile, embedded_job)

        response = self.client.chat.completions.create(
            model="gpt-4.1-mini",
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": ("You are an expert technical recruiter."),
                },
                {"role": "user", "content": prompt},
            ],
        )

        content = response.choices[0].message.content

        try:
            parsed = json.loads(content)
            llm_score = parsed["score"]
            reasoning = parsed["reasoning"]
        except Exception:
            llm_score = 0
            reasoning = "Failed to parse LLM response."

        # FINAL SCORE
        semantic_score = embedded_job.final_score

        final_score = 0.3 * semantic_score + 0.7 * llm_score

        return LLMScoredJob(
            embedded_job=embedded_job,
            llm_score=llm_score,
            llm_reasoning=reasoning,
            final_score=final_score,
        )
