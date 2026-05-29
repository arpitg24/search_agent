from abc import ABC, abstractmethod
from typing import List

from models.raw_job import RawJob


class BaseScraper(ABC):

    @abstractmethod
    async def fetch_jobs(self) -> List[RawJob]:
        """
        Fetch all jobs from source
        """
        pass
