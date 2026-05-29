import aiohttp
import asyncio

from datetime import datetime
from typing import List

from models.raw_job import RawJob

from utils.file_loader import load_company_list

from filters.lever_filters import (
    is_valid_lever_location,
    is_recent_lever_job
)
from filters.prefilters import is_valid_title

LEVER_API = "https://api.lever.co/v0/postings/{company}?mode=json"


class LeverScraper:

    def __init__(self):

        self.company_list = load_company_list(
            "data/lever_companies.txt"
        )

    async def fetch_company_jobs(
        self,
        session: aiohttp.ClientSession,
        company: str
    ) -> List[RawJob]:

        jobs = []

        try:

            url = LEVER_API.format(company=company)

            async with session.get(url) as response:

                print(f"[DEBUG] {company}: status={response.status}")

                if response.status != 200:
                    return []

                data = await response.json()

                print(f"[DEBUG] {company}: jobs returned={len(data)}")

                for job in data:

                    title = job.get("text", "")

                    location = (
                        job.get("categories", {})
                        .get("location", "")    
                    )

                    posted_at = job.get("createdAt")

                    if posted_at:
                        posted_at = datetime.fromtimestamp(
                            posted_at / 1000
                        )

                    if not is_valid_lever_location(location):
                        continue

                    if not is_recent_lever_job(posted_at):
                        continue

                    if not is_valid_title(title):
                        continue

                    description = (
                        job.get("descriptionPlain")
                        or job.get("description")
                        or ""
                    )

                    raw_job = RawJob(
                        source="lever",
                        external_id=job.get("id"),
                        company=company,
                        title=title,
                        location=location,
                        url=job.get("hostedUrl"),
                        raw_description=description,
                        posted_at=str(posted_at),
                        fetched_at=datetime.utcnow()
                    )

                    jobs.append(raw_job)

        except Exception as e:

            print(f"[Lever] Failed {company}: {e}")

        return jobs

    async def fetch_jobs(self) -> List[RawJob]:

        connector = aiohttp.TCPConnector(limit=20)

        timeout = aiohttp.ClientTimeout(total=30)

        async with aiohttp.ClientSession(
            connector=connector,
            timeout=timeout
        ) as session:

            print("lever companies",len(self.company_list))
            tasks = [
                self.fetch_company_jobs(session, company)
                for company in self.company_list
            ]

            results = await asyncio.gather(*tasks)

        jobs = []

        for result in results:
            jobs.extend(result)

        return jobs