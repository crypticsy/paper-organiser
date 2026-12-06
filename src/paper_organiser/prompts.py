import json
from importlib.resources import files
from string import Template


def _render_prompt(template_name, **values):
    """Render a versioned prompt shipped with the package."""
    resource = files("paper_organiser").joinpath("prompt_templates", template_name)
    return Template(resource.read_text(encoding="utf-8")).substitute(values)


def build_evidence_line_index(pages):
    """Index non-empty extracted lines by page and original line number."""
    source_lines = {}
    for page in pages:
        for line_number, text in enumerate(page["text"].splitlines(), start=1):
            if text.strip():
                line_id = f"P{page['page_number']}L{line_number}"
                source_lines[line_id] = text
    return source_lines

def build_prompt(document, page_count):
    """Prepare the evidence and instructions for the model."""

    pages = "\n\n".join(
        f"--- PDF page {page['page_number']} ---\n{page['text']}"
        for page in document["pages"][:page_count]
    )

    hints = document.get("affiliation_marker_hints") or []
    affiliation_hints = ""
    if hints:
        observations = "\n".join(
            f"- Ordinary text {hint['text']!r} is immediately followed "
            f"by a separate superscript {hint['superscript']!r}."
            for hint in hints
        )
        affiliation_hints = (
            "\n\nAuthor byline formatting observed on the first page:\n"
            f"{observations}\n"
            "Exclude affiliation and footnote markers from author names."
        )

    return _render_prompt(
        "identify.v2.txt",
        filename=document["filename"],
        pages=pages,
        metadata=json.dumps(document["metadata"], ensure_ascii=False),
        affiliation_hints=affiliation_hints,
    )

def build_verification_prompt(document, initial_result, page_count=3):
    """Ask the model to check the initial year extraction."""

    source_lines = build_evidence_line_index(document["pages"][:page_count])
    pages = "\n".join(
        f"{line_id} | {text}" for line_id, text in source_lines.items()
    )

    return _render_prompt(
        "verify.v3.txt",
        filename=document["filename"],
        pages=pages,
        initial_result=json.dumps(initial_result, ensure_ascii=False, indent=2),
    )
