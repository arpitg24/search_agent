import asyncio
import re
from typing import List

import aiohttp
from bs4 import BeautifulSoup

from discovery.base_discovery import BaseDiscoveryStrategy


class SitemapCrawlerStrategy(BaseDiscoveryStrategy):
    """
    Discovers Ashby companies by crawling sitemaps.
    
    Attempts to find Ashby sitemaps and extract company slugs.
    This is a secondary strategy with ~15% expected coverage.
    """
    
    ASHBY_SITEMAP_URLS = [
        "https://jobs.ashbyhq.com/sitemap.xml",
        "https://ashbyhq.com/sitemap.xml",
    ]
    
    def __init__(self):
        pass
    
    async def discover(self) -> List[str]:
        """
        Execute sitemap crawling discovery.
        
        Returns:
            List of discovered company slugs
        """
        all_companies = set()
        
        for sitemap_url in self.ASHBY_SITEMAP_URLS:
            try:
                companies = await self._crawl_sitemap(sitemap_url)
                all_companies.update(companies)
            except Exception as e:
                print(f"[SitemapCrawler] Error crawling {sitemap_url}: {str(e)}")
                continue
        
        return list(all_companies)
    
    async def _crawl_sitemap(self, sitemap_url: str) -> List[str]:
        """
        Crawl a sitemap and extract Ashby company slugs.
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
        
        companies = set()
        
        async with aiohttp.ClientSession(headers=headers) as session:
            try:
                async with session.get(sitemap_url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                    if response.status != 200:
                        return []
                    
                    xml = await response.text()
                    
                    # Parse XML sitemap
                    soup = BeautifulSoup(xml, 'xml')
                    
                    # Find all URL elements
                    urls = soup.find_all('url')
                    for url in urls:
                        loc = url.find('loc')
                        if loc:
                            url_text = loc.text
                            slug = self._extract_slug_from_url(url_text)
                            if slug:
                                companies.add(slug)
                    
                    # Also check for sitemap index (nested sitemaps)
                    sitemaps = soup.find_all('sitemap')
                    for sitemap in sitemaps:
                        loc = sitemap.find('loc')
                        if loc:
                            nested_url = loc.text
                            nested_companies = await self._crawl_sitemap(nested_url)
                            companies.update(nested_companies)
                    
            except Exception as e:
                print(f"[SitemapCrawler] Error parsing sitemap: {str(e)}")
        
        return list(companies)
    
    def _extract_slug_from_url(self, url: str) -> str:
        """
        Extract company slug from Ashby URL.
        """
        pattern = r'jobs\.ashbyhq\.com/([a-zA-Z0-9\-_]+)'
        match = re.search(pattern, url)
        
        if match:
            return match.group(1)
        
        return None
    
    def get_strategy_name(self) -> str:
        return "SitemapCrawlerStrategy"
