# search_agent — Project Context

## Purpose

A personal job-search automation pipeline that:
1. Scrapes job postings from companies using Greenhouse, Lever, and Ashby ATS
2. Discovers new Ashby companies via automated discovery engine
3. Filters, normalizes, and scores them against a candidate profile
4. Optionally re-ranks the top results using an LLM (OpenAI GPT-4.1-mini)
5. Prints a ranked list of the most relevant jobs to stdout

The pipeline is designed to run daily (hence `run_daily.py`) for a specific backend/AI engineer candidate.

---

## File Structure

```
search_agent/
├── pipeline/
│   ├── run_daily.py          # Main pipeline entrypoint and orchestrator
│   └── run_discovery.py      # Standalone Ashby discovery script
├── config/
│   └── settings.py           # Global constants: concurrency, location/role filters, thresholds
├── discovery/                # NEW: Ashby company discovery engine
│   ├── ashby_discovery.py    # Main orchestrator for discovery strategies
│   ├── base_discovery.py     # Abstract base for discovery strategies
│   └── strategies/           # Discovery strategy implementations
│       ├── search_engine.py  # Google/Bing search scraping
│       ├── sitemap_crawler.py # Sitemap discovery
│       ├── startup_directories.py # YC, Crunchbase, Wellfound
│       ├── github_crawler.py # GitHub org → Ashby detection
│       └── recursive_expander.py # Seed-based expansion
├── models/
│   ├── raw_job.py            # Dataclass: raw scraped job
│   ├── normalized_job.py     # Dataclass: cleaned/enriched job
│   ├── scored_job.py         # Dataclass: job with deterministic score + accept/reject
│   ├── embedded_job.py       # Dataclass: job with embedding vector + semantic score
│   └── llm_scored_job.py     # Dataclass: job with LLM score + reasoning + final score
├── scrapers/
│   ├── base.py               # Abstract base class: BaseScraper
│   ├── greenhouse.py         # Async Greenhouse API scraper
│   ├── lever.py              # Async Lever API scraper
│   ├── ashby.py              # Async Ashby API scraper
│   └── company_registry.py   # Loads/saves company lists from data/*.txt
├── normalizers/
│   ├── job_normalizer.py     # Cleans text, extracts skills, infers category/seniority/remote
│   └── constants.py          # KNOWN_SKILLS, ROLE_CATEGORIES, SENIORITY_MAPPING
├── filters/
│   ├── prefilters.py         # Fast location + role title pre-filters (used inside scraper)
│   ├── deterministic.py      # Rule-based scorer: category + skills + location + remote bonus
│   └── lever_filters.py      # Lever-specific location/date filters
├── embeddings/
│   ├── embedding_service.py  # Wraps BAAI/bge-large-en-v1.5 via sentence-transformers
│   └── similarity_engine.py  # Computes cosine similarity; combines with deterministic score
├── dedup/
│   └── job_deduplicator.py   # Deduplicates jobs by company + fuzzy title + semantic gap
├── llm/
│   └── relevance_scorer.py   # GPT-4.1-mini re-ranker; returns score + reasoning JSON
├── extractors/
│   └── jd_extractor.py       # Strips HTML from job pages using BeautifulSoup/lxml
├── utils/
│   ├── datetime_utils.py     # Parses timestamps; checks recency
│   └── file_loader.py        # Reads company list file, deduplicates entries
├── data/
│   ├── candidate_profile.txt # Plain-text candidate resume/profile (used as embedding + LLM context)
│   ├── greenhouse_companies.txt # One company slug per line
│   ├── lever_companies.txt   # One company slug per line
│   └── ashby_companies.txt   # One company slug per line (populated by discovery engine)
├── requirements.txt
└── .env                      # OPENAI_API_KEY (loaded via python-dotenv)
```

---

## Data Models (Chain of Wrapping)

Each stage wraps the previous model, preserving full history:

```
RawJob
  └─ NormalizedJob       (wrapped inside)
       └─ ScoredJob       (wraps NormalizedJob)
            └─ EmbeddedJob (wraps ScoredJob)
                 └─ LLMScoredJob (wraps EmbeddedJob)
```

### `RawJob` (`models/raw_job.py`)
```python
@dataclass
class RawJob:
    source: str           # always "greenhouse"
    external_id: str      # Greenhouse job ID
    company: str          # company slug
    title: str
    location: str
    url: str              # absolute_url from Greenhouse API
    raw_description: str  # HTML-stripped full JD text
    posted_at: Optional[str]
    fetched_at: datetime
```

### `NormalizedJob` (`models/normalized_job.py`)
```python
@dataclass
class NormalizedJob:
    source: str
    external_id: str
    company: str
    title: str
    normalized_title: str  # lowercased; "sde"→"software engineer", "developer"→"engineer"
    location: str
    remote: bool           # detected from location + description keywords
    description: str       # HTML-cleaned text
    skills: List[str]      # matched against KNOWN_SKILLS list
    category: str          # "backend" | "ai_ml" | "data" | "platform" | "other"
    seniority: str         # "intern"|"junior"|"mid"|"senior"|"staff"|"principal"|"lead"
    url: str
    posted_at: Optional[str]
    fetched_at: datetime
```

### `ScoredJob` (`models/scored_job.py`)
```python
@dataclass
class ScoredJob:
    normalized_job: NormalizedJob
    accepted: bool         # False if category is "other" or score < 40
    score: int             # raw deterministic score (no upper bound)
    reasons: List[str]     # human-readable scoring reasons
    rejection_reasons: List[str]
```

### `EmbeddedJob` (`models/embedded_job.py`)
```python
@dataclass
class EmbeddedJob:
    scored_job: ScoredJob
    embedding: np.ndarray        # L2-normalized job embedding
    similarity_score: float      # cosine similarity vs candidate embedding (0–1)
    final_score: float           # 0.6 * deterministic_score + 0.4 * (similarity * 100)
```

### `LLMScoredJob` (`models/llm_scored_job.py`)
```python
@dataclass
class LLMScoredJob:
    embedded_job: EmbeddedJob
    llm_score: float      # 0–100 from GPT-4.1-mini
    llm_reasoning: str    # short explanation from LLM
    final_score: float    # 0.7 * embedded_job.final_score + 0.3 * llm_score
```

---

## Pipeline Stages (in order)

### Stage 0 — Load Candidate Profile
- Reads `data/candidate_profile.txt` as a plain string.
- Used both as the embedding input and as the LLM prompt context.

### Stage 0.5 — Ashby Discovery (Optional, `--run-discovery` flag)
- Runs `AshbyDiscoveryEngine` to discover new companies using Ashby ATS.
- Executes multiple discovery strategies in parallel:
  - **SearchEngineStrategy**: Scrapes Google/Bing for Ashby job boards
  - **SitemapCrawlerStrategy**: Crawls Ashby sitemaps
  - **StartupDirectoryStrategy**: Fetches from YC, Crunchbase, Wellfound
  - **GitHubCrawlerStrategy**: Checks GitHub organizations for Ashby usage
- Deduplicates discovered companies against existing registry
- Validates discovered companies via HTTP checks (200 status, Ashby markers, job content)
- Updates `data/ashby_companies.txt` with new validated companies
- Reuses existing infrastructure for filtering, embeddings, and registry management

### Stage 1 — Scraping (`scrapers/greenhouse.py`, `scrapers/lever.py`, `scrapers/ashby.py`)
- Loads company slugs from respective registry files (Greenhouse, Lever, Ashby).
- Calls ATS APIs concurrently (max 50 concurrent via `aiohttp.TCPConnector`):
  - Greenhouse: `https://boards-api.greenhouse.io/v1/boards/{company}/jobs`
  - Lever: `https://api.lever.co/v0/postings/{company}?mode=json`
  - Ashby: `https://api.ashbyhq.com/posting-api/job-board/{company}`
- **Per-job pre-filters applied inside the scraper** (before creating RawJob):
  - **Date filter**: `posted_at` must be within last 10 days (`JOB_POSTING_DAYS_THRESHOLD`).
  - **Location filter**: location must match allowed locations (India, APAC, remote).
  - **Role filter**: title must match include keywords AND must NOT match exclude keywords.
- For passing jobs, fetches full job page HTML and strips it via `JDExtractor`.
- Returns `List[RawJob]`.

### Stage 2 — Normalization (`normalizers/job_normalizer.py`)
- Cleans raw HTML from description (strips tags, collapses whitespace).
- Normalizes title: lowercase, `sde`→`software engineer`, `developer`→`engineer`.
- Extracts skills: substring match against `KNOWN_SKILLS` (30 skills: python, java, golang, redis, mysql, postgresql, mongodb, docker, kubernetes, aws, gcp, azure, flask, fastapi, django, microservices, distributed systems, llm, rag, spark, kafka, airflow, pytorch, tensorflow).
- Infers category using `ROLE_CATEGORIES` keyword scoring (title matches weighted 3x vs description):
  - `backend`: backend, software engineer, software developer, python
  - `ai_ml`: ai engineer, machine learning, ml engineer, applied ai
  - `data`: data engineer, spark, etl
  - `platform`: platform engineer, infrastructure, distributed systems
  - `other` if no match
- Infers seniority from `SENIORITY_MAPPING`: intern, junior, associate→junior, mid, senior, staff, principal, lead. Defaults to `"mid"`.
- Detects remote if `"remote"`, `"work from home"`, or `"distributed team"` appears in location or description.
- Returns `NormalizedJob` (100% pass-through, no filtering here).

### Stage 3 — Deterministic Scoring (`filters/deterministic.py`)
- Scores each `NormalizedJob` and returns a `ScoredJob`.
- **Scoring rules:**
  - Category score: backend=30, platform=25, ai_ml=25, data=20; `other` → rejected immediately.
  - Skill bonuses: python=10, distributed systems=15, llm=15, rag=15, redis=10, aws=10, microservices=10, spark=10, kafka=10, docker=8, kubernetes=8, fastapi=8, flask=8.
  - Remote bonus: +15.
  - Location bonus: +20 if location contains bangalore/bengaluru/mumbai/pune.
  - **Minimum score threshold: 40** — jobs below this are rejected (`accepted=False`).
- Note: Seniority filtering/scoring is present in the code but commented out.
- Only jobs with `accepted=True` proceed to the next stage.

### Stage 4 — Semantic Embedding & Scoring (`embeddings/similarity_engine.py`)
- Generates a **single candidate embedding** from `candidate_profile.txt` using `EmbeddingService` (BAAI/bge-large-en-v1.5, normalized).
- For each accepted `ScoredJob`, builds a job text block (title + category + seniority + skills + description) and generates its embedding.
- Computes **cosine similarity** between candidate and job embeddings.
- Computes `final_score = 0.6 * deterministic_score + 0.4 * (similarity * 100)`.
- Returns `EmbeddedJob`.

### Stage 5 — Deduplication (`dedup/job_deduplicator.py`)
- Iterates through `EmbeddedJob` list and removes duplicates.
- Two jobs are duplicates if:
  - Same company (exact, case-insensitive), AND
  - `normalized_title` fuzzy ratio ≥ 85 (via `rapidfuzz`), OR
  - `normalized_title` fuzzy ratio ≥ 70 AND semantic score gap ≤ 0.05.

### Stage 6 — Sort
- Sorts all unique `EmbeddedJob`s by `final_score` descending.

### Stage 7 (Optional) — LLM Re-ranking (`llm/relevance_scorer.py`)
- Activated with `--use-llm` flag.
- Takes top 10 (`TOP_K_LLM`) jobs from Stage 6.
- For each job, sends a prompt to `gpt-4.1-mini` (temperature=0) containing:
  - Full candidate profile
  - Job title, company, category, skills, description (truncated to 4000 chars)
  - Evaluation dimensions: backend fit, distributed systems, AI infra, seniority, startup fit, interview likelihood
- Expects strict JSON back: `{"score": 0-100, "reasoning": "..."}`.
- Fallback: score=50, reasoning="Failed to parse LLM response." on any parse error.
- Computes `final_score = 0.7 * embedded_job.final_score + 0.3 * llm_score`.
- Re-sorts by `LLMScoredJob.final_score` descending.

### Stage 8 — Output
- **Without LLM**: prints top 20 jobs with title, company, final_score, similarity, deterministic score, category, seniority, location, remote, skills, URL.
- **With LLM**: prints top 10 jobs (same fields) plus LLM score and LLM reasoning text.

---

## Scoring Formula Summary

| Stage | Formula |
|---|---|
| Deterministic score | category_score + Σ(skill_scores) + remote_bonus + location_bonus |
| Semantic final score | `0.6 * deterministic_score + 0.4 * (cosine_similarity * 100)` |
| LLM final score | `0.7 * embedded_job.final_score + 0.3 * llm_score` |

---

## Configuration (`config/settings.py`)

| Setting | Value | Purpose |
|---|---|---|
| `MAX_CONCURRENT_REQUESTS` | 50 | Max parallel aiohttp connections |
| `REQUEST_TIMEOUT` | 30 | HTTP timeout in seconds |
| `JOB_POSTING_DAYS_THRESHOLD` | 10 | Max age of job posting in days |
| `ALLOWED_LOCATIONS` | india, bangalore, bengaluru, pune, hyderabad, gurgaon, mumbai, remote, remote india, india remote | Location pre-filter list |
| `INCLUDE_TITLE_KEYWORDS` | software engineer, backend engineer, python engineer, ai engineer, ml engineer, data engineer, etc. | Role include-list |
| `EXCLUDE_TITLE_KEYWORDS` | frontend, designer, sales, marketing, qa, sap, android, ios, react native, etc. | Role exclude-list |

---

## Running the Pipeline

```bash
# Without LLM (faster, uses semantic + deterministic scoring only)
python pipeline/run_daily.py

# With LLM re-ranking (requires OPENAI_API_KEY in .env)
python pipeline/run_daily.py --use-llm

# Run Ashby discovery before scraping
python pipeline/run_daily.py --run-discovery

# Run Ashby discovery standalone
python pipeline/run_discovery.py
python pipeline/run_discovery.py --strategies SearchEngineStrategy StartupDirectoryStrategy
```

**Required `.env`:**
```
OPENAI_API_KEY=sk-...
```

---

## Dependencies (`requirements.txt`)

| Package | Version | Purpose |
|---|---|---|
| `aiohttp` | 3.9.5 | Async HTTP scraping |
| `beautifulsoup4` | 4.12.3 | HTML parsing for JD extraction |
| `lxml` | 5.2.2 | HTML parser backend for BS4 |
| `sentence-transformers` | 2.7.0 | BAAI/bge-large-en-v1.5 embeddings |
| `torch` | ≥2.2.0 | Backend for sentence-transformers |
| `numpy` | ≥1.26.0 | Embedding array ops |
| `scikit-learn` | ≥1.4.0 | `cosine_similarity` |
| `rapidfuzz` | ≥3.9.0 | Fuzzy title deduplication |
| `openai` | ≥1.30.0 | GPT-4.1-mini LLM scoring |
| `python-dotenv` | ≥1.0.1 | Load `.env` for API key |

---

## Candidate Profile Summary (`data/candidate_profile.txt`)

Backend engineer (~3 years experience) targeting roles in:
- **Current role**: Software Developer at Enphase Energy (Flask, Redis, MySQL, MongoDB, AWS, microservices)
- **Previous**: AI infrastructure at HireQuotient (RAG pipelines, LLM ranking, semantic search)
- **Previous**: Data engineering at BNY Mellon (Apache Spark)
- **Education**: B.Tech EE, IIT Kharagpur (2019–2023)
- **Target roles**: backend engineer, platform engineer, AI infrastructure, distributed systems
- **Preferred tech**: Python, Flask, FastAPI, Redis, Kafka, Spark, AWS, Docker, Kubernetes, MongoDB, MySQL, PostgreSQL, gRPC, RAG, LLM systems, Microservices

---

## Company Lists

### `data/greenhouse_companies.txt`
108 companies scraped via Greenhouse ATS, including:
- **Infra/DevOps**: Cloudflare, HashiCorp, Temporal, Grafana, Sentry, LaunchDarkly, Docker, DigitalOcean, Netlify
- **Data/DB**: Databricks, Snowflake, ClickHouse, CockroachLabs, YugaByte, PlanetScale, Timescale, MongoDB, Redis, Supabase, Qdrant, Milvus, Weaviate, CouchBase
- **AI/LLM**: OpenAI, Anthropic, HuggingFace, Cohere, Mistral, Perplexity, Groq, Together AI, Scale AI, Weights & Biases, Replicate, Runway, Fireworks AI, Character AI, Deepgram, Relevance AI
- **Indian startups**: Razorpay, CRED, Groww, PhonePe, Zepto, Swiggy, Zomato, Flipkart, Meesho, ShareChat, Sarvam, Krutrim, TrueFoundry, Hasura, BrowserStack, Innovaccer, Freshworks, Chargebee, Zoho, ClearTax
- **Dev tools/SaaS**: Postman, GitLab, Linear, Retool, Zapier, Segment, New Relic, Airtable, Notion, Figma, Canva, Discord, Dropbox
- **Others**: Rubrik, CrowdStrike, Coinbase, Stripe, Rippling, Coursera, Elastic, Airbyte, Apollo, Confluent, Pinecone, Vercel, Atlassian, DevRev, ObserveAI, Brex, Ramp, Turing

### `data/lever_companies.txt`
Companies scraped via Lever ATS (smaller set, manually curated).

### `data/ashby_companies.txt`
Companies using Ashby ATS, populated by the discovery engine. Ashby does not provide a centralized company registry, so discovery is automated via multiple strategies (search engines, startup directories, GitHub, etc.).

---

## Key Design Decisions

1. **Pre-filtering inside the scraper**: Location, role, and date filters are applied before fetching the full JD HTML, minimizing expensive HTTP calls.
2. **Cascading model wrappers**: Each pipeline stage wraps the previous model instead of mutating it, preserving full traceability.
3. **Two-tier scoring**: Deterministic scoring is fast and rule-based (catches obvious mismatches). Semantic scoring adds nuance. LLM scoring is expensive and applied only to top-K.
4. **Deterministic minimum threshold (40)**: Jobs that don't reach 40 points are rejected before embedding, saving embedding compute.
5. **LLM is optional**: The pipeline works end-to-end without any API key. `--use-llm` flag gates all OpenAI calls.
6. **Lazy LLM import**: `LLMRelevanceScorer` is imported inside the `if use_llm:` block, so the `openai` library is not required unless LLM mode is active.
7. **Embedding model**: BAAI/bge-large-en-v1.5 with `normalize_embeddings=True` (L2 normalization), making cosine similarity equivalent to dot product.
8. **Deduplication after embedding**: Dedup runs after semantic scoring so the `similarity_score` gap can be used as an additional signal.
9. **Ashby discovery reuses existing infrastructure**: The discovery engine uses existing filters, embeddings, and registry management instead of duplicating functionality. Only the discovery strategies are new code.
