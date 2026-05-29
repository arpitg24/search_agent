import asyncio
from typing import List

import aiohttp

from discovery.base_discovery import BaseDiscoveryStrategy


class GitHubCrawlerStrategy(BaseDiscoveryStrategy):
    """
    Discovers Ashby companies by crawling GitHub organizations.
    
    Process:
    1. Fetch popular GitHub organizations
    2. Extract company websites from org profiles
    3. Check if career pages use Ashby
    
    This is a fallback strategy with ~3% expected coverage.
    """
    
    GITHUB_SEARCH_URL = "https://api.github.com/search/users"
    
    def __init__(self, max_orgs: int = 100, location: str = "india"):
        self.max_orgs = max_orgs
        self.location = location
    
    async def discover(self) -> List[str]:
        """
        Execute GitHub crawler discovery.
        
        Returns:
            List of discovered company slugs
        """
        # Fetch GitHub organizations
        orgs = await self._fetch_organizations()
        
        # Check which orgs use Ashby
        ashby_companies = await self._check_ashby_usage(orgs)
        
        return ashby_companies
    
    async def _fetch_organizations(self) -> List[dict]:
        """
        Fetch GitHub organizations using Search API with location filter.
        
        Uses GitHub Search API to find organizations in specific locations.
        """
        headers = {
            "User-Agent": (
                "Mozilla/5.0 "
                "(Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": "application/vnd.github.v3+json",
        }
        
        orgs = []
        
        async with aiohttp.ClientSession(headers=headers) as session:
            try:
                # Search for organizations in specified location
                query = f"location:{self.location}+type:org"
                url = f"{self.GITHUB_SEARCH_URL}?q={query}&per_page={self.max_orgs}"
                
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                    if response.status != 200:
                        print(f"[GitHubCrawler] GitHub API returned status {response.status}")
                        return []
                    
                    data = await response.json()
                    if "items" in data:
                        orgs = data["items"]
                    
                print(f"[GitHubCrawler] Found {len(orgs)} organizations in {self.location}")
                
            except Exception as e:
                print(f"[GitHubCrawler] Error fetching organizations: {str(e)}")
        
        return orgs[:self.max_orgs]
    
    async def _check_ashby_usage(self, orgs: List[dict]) -> List[str]:
        """
        Check which organizations use Ashby for their careers page.
        """
        ashby_slugs = []
        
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
            for org in orgs:
                # Extract company name/slug
                login = org.get("login", "").lower()
                if not login:
                    continue
                
                # Try Ashby URL
                try:
                    ashby_url = f"https://jobs.ashbyhq.com/{login}"
                    
                    async with session.get(ashby_url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                        if response.status == 200:
                            ashby_slugs.append(login)
                            print(f"[GitHubCrawler] Found Ashby company: {login}")
                
                except Exception:
                    continue
                
                # Rate limiting
                await asyncio.sleep(0.5)
        
        return ashby_slugs
    
    def get_strategy_name(self) -> str:
        return "GitHubCrawlerStrategy"
