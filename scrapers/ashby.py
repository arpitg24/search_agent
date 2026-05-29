import asyncio
from datetime import datetime, timezone
from typing import List

import aiohttp

from config.settings import (
    MAX_CONCURRENT_REQUESTS,
    REQUEST_TIMEOUT,
)
from filters.prefilters import (
    passes_location_filter,
    passes_role_filter,
)
from models.raw_job import RawJob
from scrapers.base import BaseScraper
from scrapers.company_registry import (
    load_ashby_companies,
)
from utils.datetime_utils import is_recent_job


class AshbyScraper(BaseScraper):

    BASE_URL = "https://api.ashbyhq.com/posting-api/job-board"

    def __init__(self):
        pass

    # =========================================================
    # FETCH COMPANY JOBS
    # =========================================================

    async def _fetch_company_jobs(
        self, session: aiohttp.ClientSession, company: str
    ) -> List[RawJob]:

        url = f"{self.BASE_URL}/{company}?includeCompensation=true"

        try:
            async with session.get(url, timeout=REQUEST_TIMEOUT) as response:
                if response.status != 200:
                    return []

                data = await response.json()
                jobs = []
                
                for job in data.get("jobs", []):

                    # Skip unlisted jobs
                    if not job.get("isListed", True):
                        continue

                    title = job.get("title", "")

                    location = job.get("location", "")

                    # Check secondary locations as well
                    secondary_locations = job.get("secondaryLocations", [])
                    all_locations = [location] + [loc.get("location", "") for loc in secondary_locations]
                    
                    # Use the first valid location
                    valid_location = None
                    for loc in all_locations:
                        if loc and passes_location_filter(loc):
                            valid_location = loc
                            break
                    
                    if not valid_location:
                        continue

                    posted_at = job.get("publishedAt")

                    # DATE FILTER
                    if not is_recent_job(posted_at):
                        continue

                    # ROLE FILTER
                    if not passes_role_filter(title):
                        continue

                    # Get description (prefer plain text)
                    description = (
                        job.get("descriptionPlain")
                        or job.get("descriptionHtml")
                        or ""
                    )

                    job_url = job.get("jobUrl", "")

                    raw_job = RawJob(
                        source="ashby",
                        external_id=job_url,  # Use jobUrl as ID since Ashby doesn't provide explicit ID
                        company=company,
                        title=title,
                        location=valid_location,
                        url=job_url,
                        raw_description=description,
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

        companies = load_ashby_companies()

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

            print(f"\n[INFO] Total ashby jobs: " f"{len(jobs)}\n")

            return jobs
