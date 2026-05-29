# Ashby Discovery Engine

Simplified discovery engine for finding companies using Ashby ATS. Reuses existing infrastructure for embeddings, filtering, and registry management.

## What's New

Only the discovery strategies are new - everything else reuses existing code:
- **Discovery strategies**: SearchEngine, SitemapCrawler, StartupDirectory, GitHubCrawler
- **Validation**: Uses existing filters and simple HTTP checks
- **Registry**: Extends existing `scrapers/company_registry.py`
- **Embeddings/Scoring**: Uses existing `embeddings/` and `filters/` modules

## Usage

### Standalone
```bash
python pipeline/run_discovery.py
python pipeline/run_discovery.py --strategies SearchEngineStrategy StartupDirectoryStrategy
```

### Integrated with Pipeline
```bash
python pipeline/run_daily.py --run-discovery
```

### Programmatic
```python
from discovery.ashby_discovery import AshbyDiscoveryEngine

engine = AshbyDiscoveryEngine()
stats = await engine.discover_and_update_registry()
```

## Discovery Strategies

1. **SearchEngineStrategy**: Scrapes Google/Bing for Ashby job boards
2. **SitemapCrawlerStrategy**: Crawls Ashby sitemaps
3. **StartupDirectoryStrategy**: Fetches from YC, Crunchbase, Wellfound
4. **GitHubCrawlerStrategy**: Checks GitHub organizations for Ashby usage

## File Structure

```
discovery/
├── __init__.py
├── ashby_discovery.py          # Main orchestrator
├── base_discovery.py           # Abstract base for strategies
└── strategies/                 # Discovery strategies
    ├── __init__.py
    ├── search_engine.py
    ├── sitemap_crawler.py
    ├── startup_directories.py
    ├── github_crawler.py
    └── recursive_expander.py
```

## Integration

The discovery engine updates `data/ashby_companies.txt` which is used by the existing `AshbyScraper`. No changes needed to existing scraping pipeline.
