from pathlib import Path


def load_company_file(path: str) -> list[str]:

    file_path = Path(path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    companies = []

    with open(file_path, "r") as file:

        for line in file:

            company = line.strip()

            if not company:
                continue

            companies.append(company)

    return list(set(companies))


def load_company_list(filepath: str) -> list[str]:

    with open(filepath, "r") as f:

        companies = [line.strip() for line in f.readlines() if line.strip()]

    return list(set(companies))
