"""
Ashby Discovery Engine - Simplified orchestrator

Uses existing infrastructure for:
- Embedding/similarity (embeddings/)
- Filtering (filters/)
- Company registry (scrapers/company_registry.py)

Only implements NEW discovery strategies.
"""

import asyncio
import re
from typing import List

import aiohttp

from config.settings import MAX_CONCURRENT_REQUESTS, REQUEST_TIMEOUT
from discovery.base_discovery import BaseDiscoveryStrategy
from discovery.strategies.search_engine import SearchEngineStrategy
from discovery.strategies.sitemap_crawler import SitemapCrawlerStrategy
from discovery.strategies.startup_directories import StartupDirectoryStrategy
from discovery.strategies.github_crawler import GitHubCrawlerStrategy
from scrapers.company_registry import load_ashby_companies, save_ashby_companies


class AshbyDiscoveryEngine:
    """
    Simplified Ashby discovery engine that reuses existing infrastructure.
    """
    
    def __init__(self, enable_strategies: List[str] = None):
        """
        Initialize discovery engine.
        
        Args:
            enable_strategies: List of strategy names to enable. If None, enable all.
        """
        self.strategies: List[BaseDiscoveryStrategy] = []
        self._initialize_strategies(enable_strategies)
    
    def _initialize_strategies(self, enable_strategies: List[str] = None):
        """Initialize discovery strategies."""
        all_strategies = [
            SearchEngineStrategy(),
            SitemapCrawlerStrategy(),
            StartupDirectoryStrategy(),
            GitHubCrawlerStrategy(location="india"),
        ]
        
        if enable_strategies:
            self.strategies = [
                s for s in all_strategies
                if s.get_strategy_name() in enable_strategies
            ]
        else:
            self.strategies = all_strategies
        
        print(f"[Discovery] Initialized {len(self.strategies)} strategies")
        for strategy in self.strategies:
            print(f"  - {strategy.get_strategy_name()}")
    
    async def discover_and_update_registry(self) -> dict:
        """
        Main discovery workflow.
        
        Returns:
            Dictionary with discovery statistics
        """
        stats = {
            "strategies_run": len(self.strategies),
            "companies_discovered": 0,
            "companies_validated": 0,
            "companies_added": 0,
            "total_companies": 0,
        }
        
        print("\n" + "=" * 80)
        print("ASHBY DISCOVERY ENGINE")
        print("=" * 80 + "\n")
        
        # Phase 1: Discovery
        print("[Phase 1] Running discovery strategies...")
        discovered_slugs = await self._run_discovery_strategies()
        stats["companies_discovered"] = len(discovered_slugs)
        print(f"[Phase 1] Discovered {len(discovered_slugs)} companies\n")
        
        # Phase 2: Deduplication against existing registry
        print("[Phase 2] Deduplicating against existing registry...")
        existing_slugs = set(load_ashby_companies())
        new_slugs = [s for s in discovered_slugs if s not in existing_slugs]
        stats["companies_validated"] = len(new_slugs)
        print(f"[Phase 2] {len(new_slugs)} new companies\n")
        
        # Phase 3: Validation
        print("[Phase 3] Validating new companies...")
        validated_slugs = await self._validate_companies(new_slugs)
        stats["companies_added"] = len(validated_slugs)
        print(f"[Phase 3] {len(validated_slugs)} companies passed validation\n")
        
        # Phase 4: Update Registry
        print("[Phase 4] Updating registry...")
        all_slugs = list(existing_slugs) + validated_slugs
        save_ashby_companies(all_slugs)
        stats["total_companies"] = len(all_slugs)
        
        print("\n" + "=" * 80)
        print("DISCOVERY SUMMARY")
        print("=" * 80)
        print(f"Strategies run: {stats['strategies_run']}")
        print(f"Companies discovered: {stats['companies_discovered']}")
        print(f"Companies validated: {stats['companies_validated']}")
        print(f"Companies added: {stats['companies_added']}")
        print(f"Total companies in registry: {stats['total_companies']}")
        print("=" * 80 + "\n")
        
        return stats
    
    async def _run_discovery_strategies(self) -> List[str]:
        """Run all discovery strategies in parallel."""
        tasks = [strategy.discover() for strategy in self.strategies]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        all_slugs = set()
        for result in results:
            if isinstance(result, Exception):
                print(f"[Discovery] Strategy failed: {str(result)}")
                continue
            if isinstance(result, list):
                all_slugs.update(result)
        
        return list(all_slugs)
    
    async def _validate_companies(self, slugs: List[str]) -> List[str]:
        """
        Validate companies by checking if they have active job boards.
        
        Args:
            slugs: List of company slugs to validate
            
        Returns:
            List of validated company slugs
        """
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
        
        validated = []
        
        async with aiohttp.ClientSession(
            connector=connector,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
        ) as session:
            semaphore = asyncio.Semaphore(10)  # Max 10 concurrent validations
            
            tasks = [
                self._validate_single_company(session, slug, semaphore)
                for slug in slugs
            ]
            
            results = await asyncio.gather(*tasks)
            validated = [r for r in results if r is not None]
        
        return validated
    
    async def _validate_single_company(
        self,
        session: aiohttp.ClientSession,
        slug: str,
        semaphore: asyncio.Semaphore,
    ) -> str:
        """
        Validate a single company by checking its Ashby job board.
        
        Args:
            session: aiohttp session
            slug: Company slug
            semaphore: Rate limiting semaphore
            
        Returns:
            Slug if valid, None otherwise
        """
        async with semaphore:
            try:
                url = f"https://jobs.ashbyhq.com/{slug}"
                
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status != 200:
                        return None
                    
                    # If status is 200, it's a valid Ashby page
                    # Filtering by location/title will happen in the scraper
                    print(f"[Validate] {slug}: VALID")
                    return slug
                    
            except Exception as e:
                print(f"[Validate] {slug}: ERROR - {str(e)}")
                return None
