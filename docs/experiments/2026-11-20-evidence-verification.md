# Publication-year evidence verification

## Baseline

The year verifier returns a free-text `evidence` string. The HTML report
checks each non-empty line against extracted PDF text after normalising
Unicode, whitespace, and case. Commentary appended to a quotation can
cause the entire line to fail.

## Prompt-only change

The verification prompt was revised to request one verbatim excerpt per
line and direct explanations to `correction_explanation` or `uncertainty`.

All 22 existing automated tests passed. A fresh local run on three PDFs
preserved all three proposed filenames. Champion and Udrescu passed the
evidence check. Iten still returned quotations mixed with commentary.

## Line-reference experiment

Hypothesis: asking the model to select source line IDs lets Python
retrieve verbatim evidence directly from the extracted PDF text.

Setup: local Ollama model `qwen3:4b-instruct`, JSON output, temperature 0,
120-second timeout. Extracted non-empty lines were labelled with page and
line numbers. The prompt requested a journal issue year and a list of
source line IDs. The experiment made no changes to the production verifier
or the original checkpoint.

| Paper | Pages supplied | Result |
| --- | ---: | --- |
| Iten, PhysRevLett.124.010508.pdf | 3 | Model returned an error object and no line IDs. Prompt truncation is a hypothesis. |
| Iten, PhysRevLett.124.010508.pdf | 1 | Returned 2020 and selected the journal citation plus an irrelevant editorial label. |
| Champion, Data-driven discovery of coordinates and governing equations | 1 | Returned 2019 and selected the issue date and volume/issue details, along with the online publication date and separator lines. |
| Udrescu, PhysRevE.103.043307.pdf | 1 | Returned 2021 and selected only the journal citation. |

## Decision and open questions

Keep the prompt-only improvement as the baseline. Evaluate field-specific
line references before integrating them into the production verifier.
Resolving an ID establishes the source text. Evidence relevance still
requires evaluation, particularly when two bibliographic dates share a year.

The three-page failure remains unexplained.

## Reproduction

From the repository root, activate an environment with Paper Organiser
installed and start Ollama with `qwen3:4b-instruct` available. Replace
`/path/to/PhysRevLett.124.010508.pdf` with the location of your copy of
the paper.

```bash
python examples/experiment_evidence_lines.py \
  "/path/to/PhysRevLett.124.010508.pdf" \
  --pages 1
```

The public script requests separate references for the journal issue year
and online publication year. The original single-field experiment used
the same PDF and page limit. It returned `2020`, cited the journal
citation at `P1L92`, and also selected an unrelated editorial label at
`P1L93`.

## Field-specific evidence on Champion

The revised experiment requested separate line IDs for the journal issue
year and online publication year. It used the first page of Champion's
paper with the same model and timeout as the baseline.

Both fields returned `2019`. The journal issue field selected `P1L122`
through `P1L127`, including the 5 November issue date, volume 116,
issue 45, and three separator-only lines. The online publication field
selected only `P1L118`, which reads `First published October 21, 2019.`

The model assigned both dates to the correct fields in this run. The
references establish which source text was selected. The assignment
was checked manually.

## Checking online publication evidence

The experiment checked whether a cited line contained an explicit
publication label and the reported year in the same date clause.

| Paper | Cited online evidence | Result |
| --- | --- | --- |
| Champion | `P1L118`, first published 21 October 2019 | Supported |
| Iten | `P1L55`, unrelated article text | Unsupported |
| Udrescu | `P1L7`, generic “published” date of 22 April 2021 | Unsupported under the explicit-label rule |

All three model responses proposed journal issue years supported by
their journal citations. Those assignments were reviewed manually.
The check covers single-line dates. Whether generic publisher
“published” dates qualify as online publication remains open.

## Production line-reference verification

The live four-paper rerun reproduced the expected filenames for Hardy,
Champion, Udrescu, and Iten. All displayed excerpts matched the extracted
PDF text. Iten initially lost its filename proposal. A replay showed an
empty list in the online year field and an omitted evidence array.
Normalising that specific response restored the 2020 journal issue
proposal. All 29 automated tests passed.

Champion retained the correct year, but its displayed evidence included
the volume, issue number, and first-publication date without the issue
date. Source matching therefore passed while support for the selected
journal issue year remained incomplete.

## 2026-11-30 — Journal issue year evidence fallback

In a live batch run on Champion, the verifier cited volume and issue
numbers without the issue date. Validation cleared the issue-year claim
and retained it for diagnosis. The filename remained
`Champion_2019_01.pdf`, using the explicitly supported online publication
year. The regression test and all 30 automated tests passed.

## 2026-12-01 — Structured verification prompts

- v1: Rigau retained the correct filename but was classified as a
  journal article.
- v2: Rigau was classified as a conference paper and cited the dated
  venue heading, but omitted the adjacent editors line. Darga passed.
  Champion cited the first-publication date as journal issue evidence.
- v3: Champion cited the issue date and first-publication date in their
  respective fields. Its free-text explanation still briefly conflated
  them. Darga retained its proceedings classification. Rigau retained
  its proceedings classification and still omitted the editors line.

The v3 runs used isolated PDF copies and requested up to three pages.
All three logged an unusable two-page verification response and
succeeded on the one-page retry. The active v3 template was explicitly
confirmed before the Rigau run.

## 2026-12-01 — One-page-first verification

Verification starts with one page and expands up to the configured page
limit until it finds a usable year. The identification pass still starts
with the full page budget. All 37 automated tests passed.

The fresh run on the 24-paper folder increased filename proposals from
22 to 23. McKay recovered `McKay_1981_01.pdf`, supported by the journal
heading and the volume line containing 1981. The other 22 proposals and
their year sources were preserved. Lindgren remained without a proposal.
The HTML comparison did not measure page counts or runtime gains.
