import argparse
import asyncio
import dataclasses
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dedup.job_deduplicator import (
    JobDeduplicator,
)
from embeddings.similarity_engine import (
    SimilarityEngine,
)
from filters.deterministic import (
    DeterministicScorer,
)
from normalizers.job_normalizer import (
    JobNormalizer,
)
from scrapers.greenhouse import (
    GreenhouseScraper,
)
from scrapers.lever import LeverScraper
from scrapers.ashby import AshbyScraper
from discovery.ashby_discovery import AshbyDiscoveryEngine
from llm.relevance_scorer import (
    LLMRelevanceScorer,
)

DEBUG_DIR = "data/debug"


def _json_default(obj):
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.asdict(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (np.float32, np.float64, np.int32, np.int64)):
        return obj.item()
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def save_debug_json(filename: str, data: list):
    os.makedirs(DEBUG_DIR, exist_ok=True)
    path = os.path.join(DEBUG_DIR, filename)
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=_json_default)
    print(f"[DEBUG] Saved {len(data)} records → {path}")


# MAIN PIPELINE
async def run_pipeline(use_llm: bool, run_discovery: bool = False):

    # LOAD CANDIDATE PROFILE
    with open("data/candidate_profile.txt", "r") as file:
        candidate_profile = file.read()

    # RUN ASHBY DISCOVERY (if enabled)
    if run_discovery:
        print("\n[INFO] Running Ashby discovery engine...\n")
        discovery_engine = AshbyDiscoveryEngine()
        discovery_stats = await discovery_engine.discover_and_update_registry()
        print(f"\n[INFO] Discovery complete: {discovery_stats['companies_added']} new companies\n")

    # INITIALIZE COMPONENTS
    greenhouse_scraper = GreenhouseScraper()
    lever_scraper = LeverScraper()
    ashby_scraper = AshbyScraper()
    normalizer = JobNormalizer()
    scorer = DeterministicScorer()
    similarity_engine = SimilarityEngine()
    deduplicator = JobDeduplicator()

    # OPTIONAL LLM INITIALIZATION
    llm_scorer = None
    if use_llm:
        llm_scorer = LLMRelevanceScorer()
        print("\n[INFO] LLM scoring ENABLED\n")
    else:
        print("\n[INFO] LLM scoring DISABLED\n")

    # FETCH RAW JOBS
    print("\n[INFO] Fetching jobs...\n")
    greenhouse_jobs = await greenhouse_scraper.fetch_jobs()
    lever_jobs = await lever_scraper.fetch_jobs()
    ashby_jobs = await ashby_scraper.fetch_jobs()

    raw_jobs = greenhouse_jobs + lever_jobs + ashby_jobs

    print(f"Greenhouse Jobs: {len(greenhouse_jobs)}")
    print(f"Lever Jobs: {len(lever_jobs)}")
    print(f"Ashby Jobs: {len(ashby_jobs)}")
    print(f"Total Raw Jobs: {len(raw_jobs)}")

    save_debug_json("greenhouse_jobs.json", greenhouse_jobs)
    save_debug_json("lever_jobs.json", lever_jobs)
    save_debug_json("ashby_jobs.json", ashby_jobs)

    # NORMALIZATION
    print("[INFO] Normalizing jobs...\n")

    normalized_jobs = []
    for raw_job in raw_jobs:
        normalized_job = normalizer.normalize(raw_job)
        normalized_jobs.append(normalized_job)

    print(f"[INFO] Normalized jobs: " f"{len(normalized_jobs)}\n")

    save_debug_json("normalized_jobs.json", normalized_jobs)

    # DETERMINISTIC SCORING
    print("[INFO] Running deterministic scoring...\n")

    scored_jobs = []
    for job in normalized_jobs:
        scored_job = scorer.score(job)
        if scored_job.accepted:
            scored_jobs.append(scored_job)

    print(
        f"[INFO] Accepted jobs after "
        f"deterministic filtering: "
        f"{len(scored_jobs)}\n"
    )

    # GENERATE CANDIDATE EMBEDDING
    print("[INFO] Generating candidate embedding...\n")
    candidate_embedding = similarity_engine.embedding_service.generate_embedding(
        candidate_profile
    )

    # SEMANTIC SIMILARITY
    print("[INFO] Running semantic ranking...\n")
    embedded_jobs = []
    for scored_job in scored_jobs:
        embedded_job = similarity_engine.compute_similarity(
            candidate_embedding, scored_job
        )
        embedded_jobs.append(embedded_job)

    print(f"[INFO] Semantic ranking completed " f"for {len(embedded_jobs)} jobs\n")

    # DEDUPLICATION
    print("[INFO] Deduplicating jobs...\n")
    embedded_jobs = deduplicator.deduplicate(embedded_jobs)
    print(f"[INFO] Unique jobs after deduplication: " f"{len(embedded_jobs)}\n")

    save_debug_json("embedded_jobs.json", embedded_jobs)

    # SORT BEFORE OPTIONAL LLM
    embedded_jobs.sort(key=lambda x: x.final_score, reverse=True)

    # LLM PIPELINE
    if use_llm:
        TOP_K_LLM = 10
        top_jobs = embedded_jobs[:TOP_K_LLM]
        print(f"[INFO] Sending top " f"{len(top_jobs)} jobs " f"to LLM scorer...\n")
        llm_scored_jobs = []
        for idx, embedded_job in enumerate(top_jobs, start=1):
            print(f"[INFO] LLM scoring " f"{idx}/{len(top_jobs)}...")
            llm_job = llm_scorer.score_job(candidate_profile, embedded_job)
            llm_scored_jobs.append(llm_job)
        print("\n[INFO] LLM scoring completed.\n")

        llm_scored_jobs.sort(key=lambda x: x.final_score, reverse=True)

        # FINAL OUTPUT (LLM)
        print("\n" + "=" * 120)
        print("FINAL LLM-RANKED JOBS")
        print("=" * 120 + "\n")

        for idx, llm_job in enumerate(llm_scored_jobs, start=1):
            embedded_job = llm_job.embedded_job
            scored_job = embedded_job.scored_job
            job = scored_job.normalized_job

            print("=" * 120)
            print(f"[{idx}] {job.title}")
            print(f"Company          : " f"{job.company}")
            print(f"Final Score      : " f"{llm_job.final_score:.2f}")
            print(f"LLM Score        : " f"{llm_job.llm_score}")
            print(f"Semantic Score   : " f"{embedded_job.final_score:.2f}")
            print(f"Similarity       : " f"{embedded_job.similarity_score:.4f}")
            print(f"Deterministic    : " f"{scored_job.score}")
            print(f"Category         : " f"{job.category}")
            print(f"Seniority        : " f"{job.seniority}")
            print(f"Location         : " f"{job.location}")
            print(f"Remote           : " f"{job.remote}")
            print(f"Skills           : " f"{job.skills}")
            print("\nLLM Reasoning:")
            print(f"  {llm_job.llm_reasoning}")
            print(f"\nURL: {job.url}")
            print("=" * 120 + "\n")

    # NON-LLM OUTPUT
    else:
        print("\n" + "=" * 120)
        print("FINAL SEMANTICALLY RANKED JOBS")
        print("=" * 120 + "\n")
    
        for idx, embedded_job in enumerate(embedded_jobs[:20], start=1):

            scored_job = embedded_job.scored_job
            job = scored_job.normalized_job

            print("=" * 120)
            print(f"[{idx}] {job.title}")
            print(f"Company          : " f"{job.company}")
            print(f"Final Score      : " f"{embedded_job.final_score:.2f}")
            print(f"Similarity       : " f"{embedded_job.similarity_score:.4f}")
            print(f"Deterministic    : " f"{scored_job.score}")
            print(f"Category         : " f"{job.category}")
            print(f"Seniority        : " f"{job.seniority}")
            print(f"Location         : " f"{job.location}")
            print(f"Remote           : " f"{job.remote}")
            print(f"Skills           : " f"{job.skills}")
            print(f"\nURL: {job.url}")
            print("=" * 120 + "\n")


# ENTRYPOINT
if __name__ == "__main__":

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--use-llm", action="store_true", help="Enable OpenAI LLM scoring"
    )
    parser.add_argument(
        "--run-discovery", action="store_true", help="Run Ashby discovery engine before scraping"
    )
    args = parser.parse_args()

    asyncio.run(run_pipeline(use_llm=args.use_llm, run_discovery=args.run_discovery))
