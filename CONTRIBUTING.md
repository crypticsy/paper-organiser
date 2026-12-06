# Contributing to Paper Organiser

## Reporting a problem

Open a GitHub issue with the steps to reproduce the problem, what you
expected, and what happened. Include your operating system and Python
version. For analysis issues, also include the Ollama model, if known.

Review any excerpts before posting. Leave out private PDFs, local paths,
and any checkpoint or report contents you cannot share. A small example
that reproduces the problem is helpful.

## Running the tests

From the repository root, activate a virtual environment with Python
3.15, then run:

```bash
python -m pip install -e .
python -m unittest discover -s tests -p "test_*.py" -v
```

The unit tests run without Ollama or OCR language data. GitHub Actions
runs the suite on Windows and Ubuntu.

## Proposing a change

Open a pull request describing the problem, the change, and how you
tested it. For a bug fix, include a regression test where practical.
