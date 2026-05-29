import asyncio
import re
from typing import List

import aiohttp
from bs4 import BeautifulSoup

from discovery.base_discovery import BaseDiscoveryStrategy


class RecursiveExpanderStrategy(BaseDiscoveryStrategy):
    """
    Discovers Ashby companies by recursively expanding from known companies.
    
    Process:
    1. Start with seed companies (from registry or manual list)
    2. Extract related companies from job descriptions
    3. Validate and add new companies
    4. Repeat until convergence or max depth
    
    This is a tertiary strategy with ~2% expected coverage.
    """
    
    def __init__(
        self,
        seed_companies: List[str],
        max_depth: int = 2,
        max_companies: int = 1000,
    ):
        self.seed_companies = seed_companies
        self.max_depth = max_depth
        self.max_companies = max_companies
    
    async def discover(self) -> List[str]:
        """
        Execute recursive expansion discovery.
        
        Returns:
            List of discovered company slugs
        """
        discovered = []
        visited = set(self.seed_companies)
        queue = [(company, 0) for company in self.seed_companies]
        
        while queue and len(discovered) < self.max_companies:
            company_slug, depth = queue.pop(0)
            
            if depth >= self.max_depth:
                continue
            
            # Fetch company page and extract related companies
            related = await self._extract_related_companies(company_slug)
            
            for related_slug in related:
                if related_slug not in visited:
                    visited.add(related_slug)
                    queue.append((related_slug, depth + 1))
                    discovered.append(related_slug)
                    print(f"[RecursiveExpander] Discovered: {related_slug} (depth {depth + 1})")
        
        return discovered
    
    async def _extract_related_companies(self, company_slug: str) -> List[str]:
        """
        Extract related companies from a company's job board.
        
        Looks for:
        - Competitor mentions in job descriptions
        - Company partnerships
        - Related technology mentions
        """
        url = f"https://jobs.ashbyhq.com/{company_slug}"
        
        headers = {
            "User-Agent": (
                "Mozilla/5.0 "
                "(Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        }
        
        related = set()
        
        async with aiohttp.ClientSession(headers=headers) as session:
            try:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                    if response.status != 200:
                        return []
                    
                    html = await response.text()
                    
                    # Extract company names from job descriptions
                    soup = BeautifulSoup(html, 'lxml')
                    
                    # Look for text content
                    text = soup.get_text()
                    
                    # Try to extract company names (this is heuristic)
                    # In production, you'd use NER or more sophisticated extraction
                    related.update(self._extract_company_names_heuristic(text))
                    
            except Exception as e:
                print(f"[RecursiveExpander] Error extracting from {company_slug}: {str(e)}")
        
        return list(related)
    
    def _extract_company_names_heuristic(self, text: str) -> List[str]:
        """
        Heuristic extraction of company names from text.
        
        This is a simplified approach. In production, use:
        - Named Entity Recognition (NER)
        - Company name databases
        - More sophisticated pattern matching
        """
        # Look for capitalized words that might be company names
        words = text.split()
        potential_names = set()
        
        for i in range(len(words) - 1):
            # Look for sequences of capitalized words
            if words[i][0].isupper() and words[i + 1][0].isupper():
                potential_name = f"{words[i]} {words[i + 1]}".lower().replace(" ", "-")
                
                # Filter out common non-company words
                if potential_name not in ["software-engineer", "data-scientist", "product-manager"]:
                    potential_names.add(potential_name)
        
        # Also look for Ashby URL patterns in the text
        ashby_pattern = r'jobs\.ashbyhq\.com/([a-zA-Z0-9\-_]+)'
        matches = re.findall(ashby_pattern, text)
        potential_names.update(matches)
        
        return list(potential_names)
    
    def get_strategy_name(self) -> str:
        return "RecursiveExpanderStrategy"
