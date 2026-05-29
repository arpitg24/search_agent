from abc import ABC, abstractmethod
from typing import List


class BaseDiscoveryStrategy(ABC):
    """
    Abstract base class for discovery strategies.
    
    Each strategy implements a different approach to discovering companies
    using a specific ATS (e.g., search engine scraping, sitemap crawling, etc.).
    """
    
    @abstractmethod
    async def discover(self) -> List[str]:
        """
        Execute the discovery strategy and return discovered company slugs.
        
        Returns:
            List of company slugs
        """
        pass
    
    @abstractmethod
    def get_strategy_name(self) -> str:
        """
        Return the name of this discovery strategy for logging.
        """
        pass
