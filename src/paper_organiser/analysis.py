import json
import re
from urllib.error import URLError

from paper_organiser.extraction import (
    extract_pdf_information,
    ocr_first_page,
)
from paper_organiser.ollama import ask_ollama
from paper_organiser.prompts import (
    build_prompt,
    build_verification_prompt,
    build_evidence_line_index,
)
from paper_organiser.arxiv import (
    arxiv_submission_year,
    extract_arxiv_identifier,
    extract_arxiv_stamp,
)
from paper_organiser.naming import select_year

def supports_online_publication_year(year, cited_lines):
    """Check for an explicitly labelled online publication date."""
    if not isinstance(year, str) or re.fullmatch(r"[0-9]{4}", year) is None:
        return False

    for line in cited_lines:
        label = re.search(r"\b(?:published online|first published)\b", line, re.I)
        if label is None:
            continue

        date_text = re.split(r"[;|]", line[label.end():], maxsplit=1)[0]
        if re.findall(r"\b[0-9]{4}\b", date_text) == [year]:
            return True

    return False

def _resolve_evidence_lines(pages, line_ids):
    """Resolve one field's evidence IDs against the pages sent to the model."""
    if not isinstance(line_ids, list):
        raise ValueError("Evidence line IDs must be a list.")

    source_lines = build_evidence_line_index(pages)

    excerpts = []
    for line_id in line_ids:
        if not isinstance(line_id, str) or line_id not in source_lines:
            raise ValueError(f"Invalid evidence line ID: {line_id!r}")
        excerpts.append(source_lines[line_id])

    return excerpts

def _valid_initial_response(response):
    """Check whether the model returned a usable title and author."""

    if not isinstance(response, dict) or "error" in response:
        return False

    for field in ("title", "first_author"):
        value = response.get(field)

        if not isinstance(value, str) or not value.strip():
            return False

    return True


def _valid_verification_response(response):
    """Check the format of the verifier's publication-year fields."""

    if not isinstance(response, dict) or "error" in response:
        return False

    for field in (
        "journal_issue_year",
        "online_publication_year",
        "draft_year",
    ):
        value = response.get(field)

        if not isinstance(value, str):
            return False

        if value.strip() and not re.fullmatch(r"\d{4}", value.strip()):
            return False

    document_type = response.get("document_type")

    if not isinstance(document_type, str):
        return False

    return True


def analyse_pdf(
    pdf_path,
    max_pages=3,
    model="qwen3:4b-instruct",
    timeout=120,
    verify_years=True,
    ocr_tessdata_path=None,
):
    """Extract and analyse bibliographic information from a PDF.

    The model first attempts to identify the paper. If its response is
    unusable or times out, it retries with fewer pages. An optional
    second pass checks the publication-year fields.

    The function returns results for review. It does not rename files.
    """

    if not isinstance(max_pages, int) or isinstance(max_pages, bool):
        raise ValueError("max_pages must be an integer")

    if max_pages < 1:
        raise ValueError("max_pages must be at least 1")

    document = extract_pdf_information(
        pdf_path,
        pages_to_extract=max_pages,
    )

    arxiv_id = extract_arxiv_identifier(document)

    arxiv_year = (
        arxiv_submission_year(arxiv_id)
        if arxiv_id is not None
        else None
    )

    result = {
        "filename": document["filename"],
        "initial_response": None,
        "verification_response": None,
        "initial_pages_used": None,
        "verification_pages_used": None,
        "initial_attempts": [],
        "verification_attempts": [],
        "arxiv_identifier": arxiv_id,
        "arxiv_submission_year": arxiv_year,
        "arxiv_stamp": extract_arxiv_stamp(document, arxiv_id),
    }

    available_pages = len(document["pages"])

    # First pass: identify the paper.
    for page_count in range(available_pages, 0, -1):
        prompt = build_prompt(document, page_count)

        try:
            response = ask_ollama(
                prompt,
                model=model,
                timeout=timeout,
            )
        except (
            URLError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
            KeyError,
        ) as error:
            result["initial_attempts"].append(
                f"{page_count} page(s): request failed: {error!r}"
            )
            continue

        if not _valid_initial_response(response):
            result["initial_attempts"].append(
                f"{page_count} page(s): unusable model response"
            )
            continue

        result["initial_response"] = response
        result["initial_pages_used"] = page_count
        break

    if result["initial_response"] is None or not verify_years:
        return result

    # Second pass: check the publication and draft-year information.
    attempt_count = available_pages + int(ocr_tessdata_path is not None)
    for attempt in range(1, attempt_count + 1):
        uses_ocr = attempt > available_pages
        page_count = 1 if uses_ocr else attempt
        verification_document = document
        attempt_label = "first-page OCR" if uses_ocr else f"{page_count} page(s)"

        if uses_ocr:
            try:
                ocr_text = ocr_first_page(
                    pdf_path, tessdata_path=ocr_tessdata_path
                )
            except (ImportError, OSError, RuntimeError, ValueError) as error:
                result["verification_attempts"].append(
                    f"{attempt_label}: extraction failed: {error!r}"
                )
                continue

            if not ocr_text.strip():
                result["verification_attempts"].append(
                    f"{attempt_label}: no text recovered"
                )
                continue

            verification_document = {
                **document,
                "pages": [{**document["pages"][0], "text": ocr_text}],
            }

        prompt = build_verification_prompt(
            verification_document,
            result["initial_response"],
            page_count=page_count,
        )

        try:
            response = ask_ollama(
                prompt,
                model=model,
                timeout=timeout,
            )
        except (
            URLError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
            KeyError,
        ) as error:
            result["verification_attempts"].append(
                f"{attempt_label}: request failed: {error!r}"
            )
            continue

        if (
            isinstance(response, dict)
            and response.get("online_publication_year") == []
            and response.get("online_publication_line_ids", []) == []
        ):
            response["online_publication_year"] = ""
            response["online_publication_line_ids"] = []

        if not _valid_verification_response(response):
            result["verification_attempts"].append(
                f"{attempt_label}: unusable verification response"
            )
            continue

        evidence_fields = (
            "journal_issue_line_ids",
            "online_publication_line_ids",
            "draft_line_ids",
            "arxiv_submission_line_ids",
        )
        if (
            "conference_proceedings_year" in response
            or "conference_proceedings_line_ids" in response
        ):
            evidence_fields += ("conference_proceedings_line_ids",)

        verification_pages = verification_document["pages"][:page_count]
        evidence_by_field = {}

        try:
            for field in evidence_fields:
                evidence_by_field[field] = _resolve_evidence_lines(
                    verification_pages, response.get(field)
                )
        except ValueError as error:
            result["verification_attempts"].append(
                f"{attempt_label}: invalid evidence references: {error}"
            )
            continue

        issue_year = response["journal_issue_year"].strip()
        if issue_year and not any(
            re.search(rf"\b{re.escape(issue_year)}\b", line)
            for line in evidence_by_field["journal_issue_line_ids"]
        ):
            response["unsupported_journal_issue_year"] = issue_year
            response["journal_issue_year"] = ""
            evidence_by_field["journal_issue_line_ids"] = []

        online_year = response["online_publication_year"].strip()
        if online_year and not supports_online_publication_year(
            online_year, evidence_by_field["online_publication_line_ids"]
        ):
            response["unsupported_online_publication_year"] = online_year
            response["online_publication_year"] = ""
            evidence_by_field["online_publication_line_ids"] = []

        if "conference_proceedings_line_ids" in evidence_by_field:
            proceedings_year = response.get("conference_proceedings_year", "")
            proceedings_lines = evidence_by_field["conference_proceedings_line_ids"]

            if not isinstance(proceedings_year, str) or (
                proceedings_year.strip()
                and (
                    re.fullmatch(r"[0-9]{4}", proceedings_year.strip()) is None
                    or not any(
                        re.search(rf"\b{re.escape(proceedings_year.strip())}\b", line)
                        for line in proceedings_lines
                    )
                )
            ):
                response["unsupported_conference_proceedings_year"] = proceedings_year
                response["conference_proceedings_year"] = ""
                evidence_by_field["conference_proceedings_line_ids"] = []

        excerpts = [line for lines in evidence_by_field.values() for line in lines]
        response["evidence"] = "\n".join(dict.fromkeys(excerpts))

        year, _ = select_year(response, arxiv_year=arxiv_year)

        if year or not uses_ocr:
            result["verification_response"] = response
            result["verification_pages_used"] = page_count

        if year:
            if uses_ocr:
                result["verification_text_source"] = "first-page OCR"
            break

        result["verification_attempts"].append(
            f"{attempt_label}: no usable year after evidence checks"
        )

    return result
