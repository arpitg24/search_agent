import asyncio
from typing import List

import aiohttp

from discovery.base_discovery import BaseDiscoveryStrategy


class StartupDirectoryStrategy(BaseDiscoveryStrategy):
    """
    Discovers Ashby companies by scraping startup directories.
    
    Sources:
    - YC Combinator companies
    - Crunchbase (requires API key)
    - Wellfound/AngelList
    
    This is a secondary strategy with ~20% expected coverage.
    """
    
    # YC companies directory
    YC_API_URL = "https://api.ycombinator.com/v0.1/companies"
    
    def __init__(self):
        pass
    
    async def discover(self) -> List[str]:
        """
        Execute startup directory discovery.
        
        Returns:
            List of discovered company slugs
        """
        # Try YC directory
        yc_companies = await self._fetch_yc_companies()
        ashby_companies = await self._validate_yc_companies(yc_companies)
        
        return ashby_companies
    
    async def _fetch_yc_companies(self) -> List:
        """
        Fetch companies from YC Combinator directory.
        """
        headers = {
            "User-Agent": (
                "Mozilla/5.0 "
                "(Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        }
        
        companies = []
        
        async with aiohttp.ClientSession(headers=headers) as session:
            try:
                async with session.get(self.YC_API_URL, timeout=aiohttp.ClientTimeout(total=60)) as response:
                    if response.status != 200:
                        print(f"[StartupDirectory] YC API returned status {response.status}")
                        return []
                    
                    data = await response.json()
                    # YC API might return a dict with a 'companies' key or a list directly
                    if isinstance(data, dict) and 'companies' in data:
                        companies = data['companies']
                    elif isinstance(data, list):
                        companies = data
                    else:
                        print(f"[StartupDirectory] Unexpected YC API response format")
                        return []
                    
            except Exception as e:
                print(f"[StartupDirectory] Error fetching YC companies: {str(e)}")
        
        return companies
    
    async def _validate_yc_companies(self, companies: List) -> List[str]:
        """
        Validate which YC companies use Ashby ATS.
        
        For each company, check if their career page uses Ashby.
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
            for company in companies:
                # Handle both dict and string company representations
                if isinstance(company, dict):
                    company_name = company.get("name", "").lower().replace(" ", "-").replace(".", "")
                elif isinstance(company, str):
                    company_name = company.lower().replace(" ", "-").replace(".", "")
                else:
                    continue
                
                if not company_name:
                    continue
                
                # Check if Ashby page exists
                try:
                    ashby_url = f"https://jobs.ashbyhq.com/{company_name}"
                    
                    async with session.get(ashby_url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                        if response.status == 200:
                            ashby_slugs.append(company_name)
                            print(f"[StartupDirectory] Found Ashby company: {company_name}")
                
                except Exception:
                    continue
                
                # Rate limiting
                await asyncio.sleep(0.5)
        
        return ashby_slugs
    
    def get_strategy_name(self) -> str:
        return "StartupDirectoryStrategy"
