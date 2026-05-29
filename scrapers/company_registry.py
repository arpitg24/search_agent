from pathlib import Path
from typing import List

from utils.file_loader import load_company_file


GREENHOUSE_COMPANY_FILE = "data/greenhouse_companies.txt"
ASHBY_COMPANY_FILE = "data/ashby_companies.txt"


def load_greenhouse_companies() -> list[str]:

    companies = load_company_file(GREENHOUSE_COMPANY_FILE)

    print(f"[INFO] Loaded {len(companies)} greenhouse companies")

    return companies


def load_ashby_companies() -> list[str]:

    companies = load_company_file(ASHBY_COMPANY_FILE)

    print(f"[INFO] Loaded {len(companies)} ashby companies")

    return companies


def save_ashby_companies(companies: List[str]):
    """
    Save Ashby companies to registry file.
    
    Args:
        companies: List of company slugs
    """
    file_path = Path(ASHBY_COMPANY_FILE)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(file_path, "w") as f:
        for company in sorted(set(companies)):
            f.write(f"{company}\n")
    
    print(f"[INFO] Saved {len(companies)} companies to {ASHBY_COMPANY_FILE}")
