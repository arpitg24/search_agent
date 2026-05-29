import asyncio
from datetime import datetime, timezone
from typing import List

import aiohttp

from config.settings import (
    MAX_CONCURRENT_REQUESTS,
    REQUEST_TIMEOUT,
)
from extractors.jd_extractor import JDExtractor
from filters.prefilters import (
    passes_location_filter,
    passes_role_filter,
)
from models.raw_job import RawJob
from scrapers.base import BaseScraper
from scrapers.company_registry import (
    load_greenhouse_companies,
)
from utils.datetime_utils import is_recent_job


class GreenhouseScraper(BaseScraper):

    BASE_URL = "https://boards-api.greenhouse.io/v1/boards"

    def __init__(self):
        self.jd_extractor = JDExtractor()

    # FETCH FULL JOB DESCRIPTION

    async def _fetch_full_jd(self, session: aiohttp.ClientSession, url: str) -> str:

        try:

            async with session.get(url, timeout=REQUEST_TIMEOUT) as response:

                if response.status != 200:
                    return ""

                html = await response.text()

                return self.jd_extractor.extract(html)

        except Exception:
            return ""

    # =========================================================
    # FETCH COMPANY JOBS
    # =========================================================

    async def _fetch_company_jobs(
        self, session: aiohttp.ClientSession, company: str
    ) -> List[RawJob]:

        url = f"{self.BASE_URL}/{company}/jobs"

        try:
            async with session.get(url, timeout=REQUEST_TIMEOUT) as response:
                if response.status != 200:
                    return []

                data = await response.json()
                jobs = []
                
                for job in data.get("jobs", []):

                    title = job.get("title", "")

                    location = job.get("location", {}).get("name", "")

                    posted_at = job.get("updated_at")

                    absolute_url = job.get("absolute_url", "")

                    # DATE FILTER
                    if not is_recent_job(posted_at):
                        continue

                    # LOCATION FILTER
                    if not passes_location_filter(location):
                        continue

                    # ROLE FILTER
                    if not passes_role_filter(title):
                        continue

                    # FETCH FULL JD
                    full_description = await self._fetch_full_jd(session, absolute_url)

                    raw_job = RawJob(
                        source="greenhouse",
                        external_id=str(job.get("id")),
                        company=company,
                        title=title,
                        location=location,
                        url=absolute_url,
                        raw_description=full_description,
                        posted_at=posted_at,
                        fetched_at=datetime.now(timezone.utc),
                    )

                    jobs.append(raw_job)

                if jobs:

                    print(f"[INFO] {company}: " f"{len(jobs)} matching jobs")

                return jobs

        except Exception as e:

            print(f"[ERROR] {company}: {str(e)}")

            return []

    # =========================================================
    # FETCH ALL JOBS
    # =========================================================

    async def fetch_jobs(self) -> List[RawJob]:

        companies = load_greenhouse_companies()

        connector = aiohttp.TCPConnector(limit=MAX_CONCURRENT_REQUESTS)

        headers = {
            "User-Agent": (
                "Mozilla/5.0 "
                "(Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        }

        async with aiohttp.ClientSession(
            connector=connector, headers=headers
        ) as session:

            tasks = [
                self._fetch_company_jobs(session, company) for company in companies
            ]

            results = await asyncio.gather(*tasks)

            jobs = []

            for result in results:
                jobs.extend(result)

            print(f"\n[INFO] Total greenhouse jobs: " f"{len(jobs)}\n")

            return jobs
