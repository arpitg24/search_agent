import re

from models.normalized_job import NormalizedJob
from models.raw_job import RawJob
from collections import defaultdict


from normalizers.constants import (
    KNOWN_SKILLS,
    ROLE_CATEGORIES,
    SENIORITY_MAPPING,
)


class JobNormalizer:

    # ============================================
    # MAIN NORMALIZATION FUNCTION
    # ============================================

    def normalize(self, raw_job: RawJob) -> NormalizedJob:

        clean_description = self._clean_text(raw_job.raw_description)

        normalized_title = self._normalize_title(raw_job.title)

        skills = self._extract_skills(raw_job.title, clean_description)

        category = self._infer_category(raw_job.title, clean_description)

        seniority = self._infer_seniority(raw_job.title, clean_description)

        remote = self._detect_remote(raw_job.location, clean_description)

        return NormalizedJob(
            source=raw_job.source,
            external_id=raw_job.external_id,
            company=raw_job.company,
            title=raw_job.title,
            normalized_title=normalized_title,
            location=raw_job.location,
            remote=remote,
            description=clean_description,
            skills=skills,
            category=category,
            seniority=seniority,
            url=raw_job.url,
            posted_at=raw_job.posted_at,
            fetched_at=raw_job.fetched_at,
        )

    # CLEAN TEXT
    def _clean_text(self, text: str) -> str:

        if not text:
            return ""

        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text)

        return text.strip()

    # NORMALIZE TITLE
    def _normalize_title(self, title: str) -> str:

        title = title.lower().strip()

        replacements = {
            "sde": "software engineer",
            "developer": "engineer",
        }

        for old, new in replacements.items():
            title = title.replace(old, new)

        return title

    # SKILL EXTRACTION
    def _extract_skills(self, title: str, description: str) -> list[str]:

        combined_text = (f"{title} {description}").lower()

        found_skills = []

        for skill in KNOWN_SKILLS:

            if skill.lower() in combined_text:
                found_skills.append(skill)

        return sorted(list(set(found_skills)))

    # CATEGORY INFERENCE
    def _infer_category(self, title: str, description: str) -> str:

        combined_text = (f"{title} {description}").lower()
        category_scores = defaultdict(int)

        for category, keywords in ROLE_CATEGORIES.items():
            for keyword in keywords:
                if keyword in combined_text:
                    # weighted scoring
                    # title matches are stronger than description matches

                    if keyword in title.lower():
                        category_scores[category] += 3
                    else:
                        category_scores[category] += 1

        if not category_scores:
            return "other"

        return max(category_scores, key=category_scores.get)

    # SENIORITY INFERENCE
    def _infer_seniority(self, title: str, description: str) -> str:

        combined_text = (f"{title} {description}").lower()
        seniority_scores = defaultdict(int)

        for keyword, level in SENIORITY_MAPPING.items():

            if keyword in combined_text:
                seniority_scores[level] += 1

        if not seniority_scores:
            return "mid"

        return max(seniority_scores, key=seniority_scores.get)

    # REMOTE DETECTION
    def _detect_remote(self, location: str, description: str) -> bool:

        combined_text = (f"{location} {description}").lower()

        remote_keywords = [
            "remote",
            "work from home",
            "distributed team",
        ]

        return any(keyword in combined_text for keyword in remote_keywords)
