#!/usr/bin/env python3
"""
Standalone script for running the Ashby discovery engine.

Usage:
    python pipeline/run_discovery.py
    python pipeline/run_discovery.py --strategies SearchEngineStrategy StartupDirectoryStrategy
"""

import argparse
import asyncio
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from discovery.ashby_discovery import AshbyDiscoveryEngine


async def main():
    parser = argparse.ArgumentParser(description="Run Ashby discovery engine")
    parser.add_argument(
        "--strategies",
        nargs="+",
        help="Specific strategies to run (e.g., SearchEngineStrategy StartupDirectoryStrategy)",
    )
    
    args = parser.parse_args()
    
    # Initialize discovery engine
    engine = AshbyDiscoveryEngine(enable_strategies=args.strategies)
    
    # Discover new companies
    print("\n[INFO] Running discovery engine...\n")
    stats = await engine.discover_and_update_registry()
    print(f"\n[INFO] Discovery complete!\n")


if __name__ == "__main__":
    asyncio.run(main())
