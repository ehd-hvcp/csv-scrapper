#!/usr/bin/env python3
"""
classify.py — Classify companies from a CSV using Claude Code (no API key needed).

Requires Claude Code to be installed and logged in.

Usage:
    python classify.py input.csv --name "name" --url "website"
    python classify.py input.csv --name "name" --url "website" --resume
    python classify.py input.csv --name "name" --url "website" --redo-errors
"""

import argparse
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

VALID_CATEGORIES = {
    "Health System", "Non-Profit", "National Chain",
    "Franchise", "Regional", "Local Business", "Unknown"
}

CLASSIFICATION_PROMPT = """You are a business research assistant. Classify this company into exactly one of these categories (priority order — assign the highest-priority that applies):

1. Health System — Large integrated health system or hospital network (Kaiser, HCA, Ascension, etc.)
2. Non-Profit — 501(c)(3) or equivalent non-profit organization
3. National Chain — For-profit operating in many states under centralized corporate ownership (Amedisys, LHC Group, etc.)
4. Franchise — Franchised model with individual ownership under a national brand (Home Instead, Visiting Angels, etc.)
5. Regional — For-profit operating in multiple states or large region, but not nationwide
6. Local Business — For-profit operating in a single market (city or county)
7. Unknown — Cannot be determined

Company:
  Name: {name}
  Website: {url}

Rules:
- Base your answer on your knowledge of this company and its website
- The "category" value MUST be one of exactly these 7 strings: "Health System", "Non-Profit", "National Chain", "Franchise", "Regional", "Local Business", "Unknown"
- Respond ONLY with valid JSON, nothing else:
{{"category": "<one of the 7 categories>", "notes": "<1-2 sentence reason>"}}"""


def classify_company(name: str, url: str) -> dict:
    """Classify a company by calling the claude CLI."""
    prompt = CLASSIFICATION_PROMPT.format(
        name=name or "(unknown)",
        url=url or "(not provided)",
    )

    try:
        result = subprocess.run(
            ["claude", "-p", prompt],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode != 0:
            return {"category": "Unknown", "notes": f"Error: claude CLI returned code {result.returncode}: {result.stderr.strip()}"}

        text = result.stdout.strip()
        parsed = _parse_json(text)
        if parsed and parsed.get("category") in VALID_CATEGORIES:
            return parsed

        # Retry once
        print(f"    Retrying parse for: {name}")
        parsed = _parse_json(text)
        if parsed and parsed.get("category") in VALID_CATEGORIES:
            return parsed

        return {"category": "Unknown", "notes": f"Error: Could not parse response: {text[:100]}"}

    except subprocess.TimeoutExpired:
        return {"category": "Unknown", "notes": "Error: Request timed out"}
    except FileNotFoundError:
        print("Error: 'claude' command not found. Make sure Claude Code is installed.")
        sys.exit(1)
    except Exception as e:
        return {"category": "Unknown", "notes": f"Error: {e}"}


def _parse_json(text: str) -> dict | None:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError:
            pass
    return None


def process_csv(input_path: str, name_col: str, url_col: str, resume: bool, redo_errors: bool) -> None:
    input_file = Path(input_path)
    if not input_file.exists():
        print(f"Error: File not found: {input_path}")
        sys.exit(1)

    output_path = input_file.parent / f"{input_file.stem}_classified{input_file.suffix}"

    with open(input_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames

        if not fieldnames:
            print("Error: CSV has no headers.")
            sys.exit(1)

        if name_col not in fieldnames:
            print(f"Error: Column '{name_col}' not found. Available columns: {', '.join(fieldnames)}")
            sys.exit(1)

        rows = list(reader)

    total = len(rows)
    output_fields = list(fieldnames) + ["Category", "Notes"]

    # --redo-errors: reprocess rows with API errors or invalid categories
    if redo_errors and output_path.exists():
        with open(output_path, newline="", encoding="utf-8") as f:
            existing = list(csv.DictReader(f))

        classified = {}
        for i, row in enumerate(existing):
            notes = row.get("Notes", "")
            category = row.get("Category", "")
            if not notes.startswith("Error:") and category in VALID_CATEGORIES:
                classified[i] = {"category": category, "notes": notes}

        error_count = len(existing) - len(classified)
        print(f"Re-processing {error_count} rows that failed or had invalid categories...")

        with open(output_path, "w", newline="", encoding="utf-8") as out_f:
            writer = csv.DictWriter(out_f, fieldnames=output_fields)
            writer.writeheader()

            for i, row in enumerate(rows):
                name = row.get(name_col, "").strip()
                url = row.get(url_col, "").strip() if url_col in fieldnames else ""

                if i in classified:
                    row["Category"] = classified[i]["category"]
                    row["Notes"] = classified[i]["notes"]
                    print(f"Skipping {i+1}/{total}: {name} (already classified)")
                else:
                    print(f"Processing {i+1}/{total}: {name or '(unnamed)'}...")
                    result = classify_company(name, url)
                    row["Category"] = result.get("category", "Unknown")
                    row["Notes"] = result.get("notes", "")

                writer.writerow(row)
                out_f.flush()

        print(f"\nDone! Output written to: {output_path}")
        return

    # --resume: skip rows already in the output file
    already_done = 0
    if resume and output_path.exists():
        with open(output_path, newline="", encoding="utf-8") as f:
            already_done = sum(1 for _ in csv.DictReader(f))
        print(f"Resuming from row {already_done + 1} ({already_done} already done)")

    file_mode = "a" if resume and already_done > 0 else "w"
    with open(output_path, file_mode, newline="", encoding="utf-8") as out_f:
        writer = csv.DictWriter(out_f, fieldnames=output_fields)
        if file_mode == "w":
            writer.writeheader()

        for i, row in enumerate(rows, start=1):
            if i <= already_done:
                continue

            name = row.get(name_col, "").strip()
            url = row.get(url_col, "").strip() if url_col in fieldnames else ""

            print(f"Processing {i}/{total}: {name or '(unnamed)'}...")

            result = classify_company(name, url)
            row["Category"] = result.get("category", "Unknown")
            row["Notes"] = result.get("notes", "")
            writer.writerow(row)
            out_f.flush()

    print(f"\nDone! Output written to: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Classify companies from a CSV using Claude Code (no API key needed)."
    )
    parser.add_argument("input", help="Path to input CSV file")
    parser.add_argument("--name", default="name", help="Column containing company names (default: 'name')")
    parser.add_argument("--url", default="website", help="Column containing website URLs (default: 'website')")
    parser.add_argument("--resume", action="store_true", help="Skip rows already in the output file")
    parser.add_argument("--redo-errors", action="store_true", help="Re-process rows that failed or have invalid categories")
    args = parser.parse_args()
    process_csv(args.input, args.name, args.url, args.resume, args.redo_errors)


if __name__ == "__main__":
    main()
