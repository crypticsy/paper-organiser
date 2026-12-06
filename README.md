# Paper Organiser

A Python library for reviewing and organising academic PDF filenames.

The library extracts text and metadata from PDFs, uses a local Ollama model
to propose bibliographic information, and checks publication years in a
separate model pass. Proposals are intended for human review before files
are renamed.

## Naming convention

Filenames follow:

```text
FirstAuthorSurname_Year_Order.pdf
```

For example:

```text
Ivanov_2020_01.pdf
Ivanov_2020_02.pdf
```

A `~` immediately before `.pdf` marks a paper as read:

```text
Ivanov_2020_01~.pdf
```

Existing filenames following the convention are skipped. Their order
numbers remain reserved.

## Requirements

- Python 3.15 or later
- Ollama running locally with `qwen3:4b-instruct` available for the example

The base installation includes PyMuPDF and Jinja2. When using the
Python API, you can specify a different Ollama model.

## Quick start

From the repository root, with a virtual environment active, install
Paper Organiser:

```bash
python -m pip install .
```

With Ollama running, replace `/path/to/your/papers` with the folder
containing your PDFs:

```bash
python examples/review_folder.py "/path/to/your/papers"
```

The example saves a JSON checkpoint and an HTML review report in the
papers folder. Open the report to inspect the proposed filenames and
their supporting evidence before approving any renames.

For an editable installation while developing Paper Organiser, use
`python -m pip install -e .` from the repository root.

## Analyse a Folder

```python
from pathlib import Path

from paper_organiser.batch import analyse_folder
from paper_organiser.reporting import create_review_table

folder = Path(r"C:\path\to\your\papers")

results = analyse_folder(
    folder,
    max_pages=3,
    model="qwen3:4b-instruct",
    timeout=120,
)

report = create_review_table(
    results,
    pdf_directory=folder,
)

print("Review table:", report)
```

The first run creates these files in the PDF folder:

- `paper_organiser_results.json` — checkpoint and detailed model responses.
- `paper_organiser_review.html` — proposals and evidence checks.

The analysis does not rename PDFs. Results are saved after each paper, so
a later call with the same folder and settings can resume. To retry saved
analysis failures, pass `retry_failed=True` to `analyse_folder()`.

To regenerate an existing HTML report explicitly:

```python
create_review_table(results, pdf_directory=folder, overwrite=True)
```

## Optional OCR fallback

OCR can help when the PDF's text layer is missing or corrupt. To enable
it, install the optional dependency from the repository root:

```bash
python -m pip install '.[ocr]'
```

Place the English language data file `eng.traineddata` in a directory
of your choice. Pass the directory to `analyse_folder()`:

```python
from pathlib import Path

from paper_organiser.batch import analyse_folder

results = analyse_folder(
    Path("/path/to/your/papers"),
    ocr_tessdata_path=Path("/path/to/tessdata"),
)
```

Paper Organiser first tries to verify the year using extracted PDF text.
If those attempts do not establish a usable year, it uses `tesserocr`
to read the first page and tries verification again. The Windows setup
tested for this project used the `tesserocr` wheel without a separate
`tesseract` command on `PATH`.

## Review and Rename

Check the first author, year, evidence and proposed filename before
approving a paper. The evidence comparison checks whether quoted text
appears in the extracted PDF text; it does not establish that the model's
interpretation is correct.

Preview explicitly approved files:

```python
from paper_organiser.renaming import rename_approved

approved = ["original filename.pdf"]

preview = rename_approved(
    folder,
    results,
    approved_filenames=approved,
)

print(preview)
```

After reviewing the preview, apply the renames:

```python
rename_approved(
    folder,
    results,
    approved_filenames=approved,
    apply=True,
)
```

The function checks source hashes and destination names before applying
the batch. Completed changes are recorded in
`paper_organiser_rename_log.csv` in the PDF folder.

## Year selection

After verification, Paper Organiser uses the first applicable year in
this order:

1. The journal issue year.
2. The online publication year.
3. The proceedings year for a document classified as a conference paper.
4. The draft year for a document classified as a working paper, flagged
   for review.
5. The original submission year encoded in the arXiv identifier for a
   document classified as an arXiv preprint.

If verification fails, Paper Organiser can still propose a filename for
review when it has identified an arXiv submission year and found a
matching arXiv stamp in the PDF. The result retains the status
`Year verification failed`.

Review the cited evidence and the proposed year before approving a rename.
