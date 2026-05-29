import asyncio
import re
from typing import List

import aiohttp

from discovery.base_discovery import BaseDiscoveryStrategy


class SearchEngineStrategy(BaseDiscoveryStrategy):
    """
    Discovers Ashby companies by scraping search engine results.
    
    Uses Google/Bing search queries to find companies using Ashby ATS.
    This is the primary discovery strategy with ~60% expected coverage.
    """
    
    SEARCH_QUERIES = [
        # General Ashby discovery
        'site:jobs.ashbyhq.com',
        
        # Backend engineering focused
        'site:jobs.ashbyhq.com "backend engineer"',
        'site:jobs.ashbyhq.com "backend developer"',
        'site:jobs.ashbyhq.com "software engineer" backend',
        
        # Platform/Infrastructure focused
        'site:jobs.ashbyhq.com "platform engineer"',
        'site:jobs.ashbyhq.com "infrastructure engineer"',
        'site:jobs.ashbyhq.com "distributed systems"',
        
        # AI/ML focused
        'site:jobs.ashbyhq.com "AI engineer"',
        'site:jobs.ashbyhq.com "ML engineer"',
        'site:jobs.ashbyhq.com "machine learning engineer"',
        'site:jobs.ashbyhq.com "LLM"',
        'site:jobs.ashbyhq.com "applied AI"',
        
        # India/APAC focused
        'site:jobs.ashbyhq.com "India"',
        'site:jobs.ashbyhq.com "Bangalore"',
        'site:jobs.ashbyhq.com "remote India"',
        
        # Devtools focused
        'site:jobs.ashbyhq.com "devtools"',
        'site:jobs.ashbyhq.com "developer tools"',
        
        # Data engineering
        'site:jobs.ashbyhq.com "data engineer"',
        'site:jobs.ashbyhq.com "data infrastructure"',
    ]
    
    def __init__(
        self,
        max_results_per_query: int = 100,
        rate_limit_delay: float = 1.0,
    ):
        self.max_results_per_query = max_results_per_query
        self.rate_limit_delay = rate_limit_delay
    
    async def discover(self) -> List[str]:
        """
        Execute search engine discovery.
        
        Returns:
            List of discovered company slugs
        """
        # Use custom scraping (production would use SerpAPI or similar)
        companies = await self._scrape_google_search()
        
        # Deduplicate
        return list(set(companies))
    
    async def _scrape_google_search(self) -> List[str]:
        """
        Scrape Google search results for Ashby companies.
        
        In production, this would use SerpAPI or a proper search API.
        For now, we'll implement a basic scraping approach.
        """
        companies = set()
        
        headers = {
            "User-Agent": (
                "Mozilla/5.0 "
                "(Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        }
        
        async with aiohttp.ClientSession(headers=headers) as session:
            for query in self.SEARCH_QUERIES:
                try:
                    # Add delay between queries to respect rate limits
                    await asyncio.sleep(self.rate_limit_delay)
                    
                    url = f"https://www.google.com/search?q={query}&num={self.max_results_per_query}"
                    
                    async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                        if response.status != 200:
                            continue
                        
                        html = await response.text()
                        
                        # Extract company slugs from URLs
                        slugs = self._extract_ashby_slugs(html)
                        companies.update(slugs)
                        
                        print(f"[SearchEngine] Query '{query}': Found {len(slugs)} new companies")
                        
                except Exception as e:
                    print(f"[SearchEngine] Error for query '{query}': {str(e)}")
                    continue
        
        return list(companies)
    
    def _extract_ashby_slugs(self, html: str) -> List[str]:
        """
        Extract Ashby company slugs from search results HTML.
        
        Pattern: jobs.ashbyhq.com/{company_slug}
        """
        # Regex pattern to match Ashby URLs
        pattern = r'jobs\.ashbyhq\.com/([a-zA-Z0-9\-_]+)'
        
        matches = re.findall(pattern, html)
        
        # Deduplicate and return
        return list(set(matches))
    
    def get_strategy_name(self) -> str:
        return "SearchEngineStrategy"
