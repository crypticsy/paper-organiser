import argparse
import json

from pathlib import Path

from paper_organiser.extraction import extract_pdf_information
from paper_organiser.ollama import ask_ollama
from paper_organiser.analysis import supports_online_publication_year

INSTRUCTIONS = """
Identify the journal issue year and the online publication year of the
target article using the numbered PDF text below.

The journal issue year comes from the journal's issue date or citation.
The online publication year comes from a date explicitly labelled
"published online" or "first published". Ignore received and accepted dates.

Return one JSON object with exactly four fields:
- journal_issue_year: a four-digit string, or an empty string if unknown.
- journal_issue_line_ids: IDs of only the lines supporting the issue year.
- online_publication_year: a four-digit string, or an empty string if unknown.
- online_publication_line_ids: IDs of only the lines supporting the online year.

Each line-ID field must be a JSON array of IDs copied exactly from the
numbered text. If a year is unknown, return an empty array for its evidence.
Keep issue evidence and online publication evidence separate, even when the
years are identical. Use the smallest set of lines that supports each year.

Numbered PDF text:
"""


def main():
    parser = argparse.ArgumentParser(
        description="Test journal issue evidence selection using PDF line IDs."
    )
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--pages", type=int, default=1)
    args = parser.parse_args()

    if args.pages < 1:
        parser.error("--pages must be at least 1")

    document = extract_pdf_information(args.pdf, pages_to_extract=args.pages)
    source_lines = {}
    for page in document["pages"]:
        for line_number, text in enumerate(page["text"].splitlines(), start=1):
            if text.strip():
                line_id = f"P{page['page_number']}L{line_number}"
                source_lines[line_id] = text

    numbered_text = "\n".join(
        f"{line_id} | {text}" for line_id, text in source_lines.items()
    )
    response = ask_ollama(
        INSTRUCTIONS + numbered_text,
        model="qwen3:4b-instruct",
        timeout=120,
    )
    print("Model response:")
    print(json.dumps(response, ensure_ascii=False, indent=2))

    if not isinstance(response, dict):
        raise SystemExit("Expected a JSON object.")

    for field in ("journal_issue_line_ids", "online_publication_line_ids"):
        line_ids = response.get(field)
        if not isinstance(line_ids, list):
            raise SystemExit(f"Expected {field} to be a JSON array.")

        print(f"\n{field}:")
        for line_id in line_ids:
            if not isinstance(line_id, str) or line_id not in source_lines:
                raise SystemExit(f"Invalid source line ID in {field}: {line_id!r}")
            print(f"{line_id} | {source_lines[line_id]}")

    online_year = response.get("online_publication_year")
    online_lines = [
        source_lines[line_id]
        for line_id in response["online_publication_line_ids"]
    ]

    if online_year == "" and not online_lines:
        print("\nOnline publication evidence: no year claimed")
    elif supports_online_publication_year(online_year, online_lines):
        print(f"\nOnline publication evidence: supported ({online_year})")
    else:
        print("\nOnline publication evidence: unsupported")


if __name__ == "__main__":
    main()
