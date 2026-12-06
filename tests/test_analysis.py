import unittest
from unittest.mock import patch

from paper_organiser.analysis import analyse_pdf


class TestVerificationEvidence(unittest.TestCase):
    def test_retries_invalid_reference_and_resolves_evidence_from_retry(self):
        citation = "Journal of Example Research 12 (2020)"
        document = {
            "filename": "example.pdf",
            "metadata": {},
            "pages": [
                {"page_number": 1, "text": citation},
                {"page_number": 2, "text": "Text on the second page."},
            ],
        }
        valid_verification = {
            "document_type": "journal article",
            "journal_issue_year": "2020",
            "online_publication_year": "",
            "draft_year": "",
            "journal_issue_line_ids": ["P1L1"],
            "online_publication_line_ids": [],
            "draft_line_ids": [],
            "arxiv_submission_line_ids": [],
            "correction_explanation": "",
            "uncertainty": "",
        }
        invalid_verification = {
            **valid_verification,
            "journal_issue_line_ids": ["P2L1"],
        }
        initial_response = {"title": "Example paper", "first_author": "A. Author"}

        with (
            patch(
                "paper_organiser.analysis.extract_pdf_information",
                return_value=document,
            ),
            patch(
                "paper_organiser.analysis.ask_ollama",
                side_effect=[initial_response, invalid_verification, valid_verification],
            ) as ask,
        ):
            result = analyse_pdf("example.pdf", max_pages=2)

        self.assertEqual(ask.call_count, 3)
        first_verification_prompt = ask.call_args_list[1].args[0]
        retry_prompt = ask.call_args_list[2].args[0]
        self.assertIn(f"P1L1 | {citation}", first_verification_prompt)
        self.assertNotIn("Text on the second page.", first_verification_prompt)
        self.assertIn("P2L1 | Text on the second page.", retry_prompt)
        self.assertEqual(result["verification_pages_used"], 2)
        self.assertIn("P2L1", result["verification_attempts"][0])
        verification = result["verification_response"]
        self.assertEqual(verification["journal_issue_line_ids"], ["P1L1"])
        self.assertEqual(verification["evidence"], citation)

    def test_clears_online_year_when_valid_reference_is_unrelated(self):
        citation = "PHYSICAL REVIEW LETTERS 124, 010508 (2020)"
        document = {
            "filename": "example.pdf",
            "metadata": {},
            "pages": [
                {
                    "page_number": 1,
                    "text": f"{citation}\nof the physical system.",
                }
            ],
        }
        initial_response = {"title": "Example paper", "first_author": "A. Author"}
        verification_response = {
            "document_type": "journal article",
            "journal_issue_year": "2020",
            "online_publication_year": "2020",
            "draft_year": "",
            "journal_issue_line_ids": ["P1L1"],
            "online_publication_line_ids": ["P1L2"],
            "draft_line_ids": [],
            "arxiv_submission_line_ids": [],
            "correction_explanation": "",
            "uncertainty": "",
        }

        with (
            patch(
                "paper_organiser.analysis.extract_pdf_information",
                return_value=document,
            ),
            patch(
                "paper_organiser.analysis.ask_ollama",
                side_effect=[initial_response, verification_response],
            ) as ask,
        ):
            result = analyse_pdf("example.pdf", max_pages=1)

        self.assertEqual(ask.call_count, 2)
        verification = result["verification_response"]
        self.assertEqual(verification["journal_issue_year"], "2020")
        self.assertEqual(verification["online_publication_year"], "")
        self.assertEqual(verification["unsupported_online_publication_year"], "2020")
        self.assertEqual(verification["online_publication_line_ids"], ["P1L2"])
        self.assertEqual(verification["evidence"], citation)

    def test_keeps_issue_year_when_absent_online_year_is_an_empty_list(self):
        citation = "PHYSICAL REVIEW LETTERS 124, 010508 (2020)"
        document = {
            "filename": "example.pdf",
            "metadata": {},
            "pages": [{"page_number": 1, "text": citation}],
        }
        initial_response = {"title": "Example paper", "first_author": "A. Author"}
        verification_response = {
            "document_type": "journal article",
            "journal_issue_year": "2020",
            "online_publication_year": [],
            "draft_year": "",
            "journal_issue_line_ids": ["P1L1"],
            "draft_line_ids": [],
            "arxiv_submission_line_ids": [],
        }

        with (
            patch(
                "paper_organiser.analysis.extract_pdf_information",
                return_value=document,
            ),
            patch(
                "paper_organiser.analysis.ask_ollama",
                side_effect=[initial_response, verification_response],
            ) as ask,
        ):
            result = analyse_pdf("example.pdf", max_pages=1)

        self.assertEqual(ask.call_count, 2)
        verification = result["verification_response"]
        self.assertEqual(verification["journal_issue_year"], "2020")
        self.assertEqual(verification["online_publication_year"], "")
        self.assertEqual(verification["online_publication_line_ids"], [])
        self.assertEqual(verification["evidence"], citation)

    def test_online_evidence_cannot_support_an_uncited_issue_year(self):
        online_date = "First published October 21, 2019."
        document = {
            "filename": "champion.pdf",
            "metadata": {},
            "pages": [{
                "page_number": 1,
                "text": f"{online_date}\nNovember 5, 2019\nvol. 116\n|\nno. 45",
            }],
        }
        initial_response = {
            "title": "Data-driven discovery of coordinates and governing equations",
            "first_author": "Kathleen Champion",
        }
        verification_response = {
            "document_type": "journal article",
            "journal_issue_year": "2019",
            "online_publication_year": "2019",
            "draft_year": "",
            "journal_issue_line_ids": ["P1L3", "P1L4", "P1L5"],
            "online_publication_line_ids": ["P1L1"],
            "draft_line_ids": [],
            "arxiv_submission_line_ids": [],
            "correction_explanation": "",
            "uncertainty": "",
        }

        with (
            patch(
                "paper_organiser.analysis.extract_pdf_information",
                return_value=document,
            ),
            patch(
                "paper_organiser.analysis.ask_ollama",
                side_effect=[initial_response, verification_response],
            ),
        ):
            result = analyse_pdf("champion.pdf", max_pages=1)

        verification = result["verification_response"]
        self.assertEqual(verification["journal_issue_year"], "")
        self.assertEqual(verification["online_publication_year"], "2019")
        self.assertEqual(verification["evidence"], online_date)

    def test_resolves_conference_proceedings_year_evidence(self):
        conference_notice = "DAC 2004, June 7–11, 2004, San Diego, California, USA."
        document = {
            "filename": "dac04_darga_symmetry.pdf",
            "metadata": {},
            "pages": [{"page_number": 1, "text": conference_notice}],
        }
        initial_response = {
            "title": "Exploiting Structure in Symmetry Detection for CNF",
            "first_author": "Paul T. Darga",
        }
        verification_response = {
            "document_type": "conference paper",
            "journal_issue_year": "",
            "online_publication_year": "",
            "draft_year": "",
            "conference_proceedings_year": "2004",
            "journal_issue_line_ids": [],
            "online_publication_line_ids": [],
            "draft_line_ids": [],
            "arxiv_submission_line_ids": [],
            "conference_proceedings_line_ids": ["P1L1"],
            "correction_explanation": "",
            "uncertainty": "",
        }

        with (
            patch(
                "paper_organiser.analysis.extract_pdf_information",
                return_value=document,
            ),
            patch(
                "paper_organiser.analysis.ask_ollama",
                side_effect=[initial_response, verification_response],
            ),
        ):
            result = analyse_pdf("dac04_darga_symmetry.pdf", max_pages=1)

        verification = result["verification_response"]
        self.assertIsNotNone(verification)
        self.assertEqual(verification["conference_proceedings_year"], "2004")
        self.assertEqual(verification["evidence"], conference_notice)

    def test_verification_stops_after_one_page_with_supported_year(self):
        citation = "Journal of Example Research 30 (1981)"
        document = {
            "filename": "example.pdf",
            "metadata": {},
            "pages": [
                {"page_number": 1, "text": citation},
                {"page_number": 2, "text": "Second-page body text."},
                {"page_number": 3, "text": "Third-page body text."},
            ],
        }
        initial_response = {"title": "Example paper", "first_author": "A. Author"}
        verification_response = {
            "document_type": "journal article",
            "journal_issue_year": "1981",
            "journal_issue_line_ids": ["P1L1"],
            "online_publication_year": "",
            "online_publication_line_ids": [],
            "draft_year": "",
            "draft_line_ids": [],
            "arxiv_submission_line_ids": [],
            "conference_proceedings_year": "",
            "conference_proceedings_line_ids": [],
        }

        with (
            patch(
                "paper_organiser.analysis.extract_pdf_information",
                return_value=document,
            ),
            patch(
                "paper_organiser.analysis.ask_ollama",
                side_effect=[initial_response, verification_response],
            ) as ask,
        ):
            result = analyse_pdf("example.pdf", max_pages=3)

        self.assertEqual(result["verification_pages_used"], 1)
        self.assertEqual(result["verification_response"]["evidence"], citation)
        self.assertEqual(ask.call_count, 2)
        verification_prompt = ask.call_args_list[1].args[0]
        self.assertIn(f"P1L1 | {citation}", verification_prompt)
        self.assertNotIn("Second-page body text.", verification_prompt)
        self.assertNotIn("Third-page body text.", verification_prompt)

    def test_expands_when_resolved_evidence_does_not_support_year(self):
        citation = "Journal of Example Research 30 (1981)"
        document = {
            "filename": "example.pdf",
            "metadata": {},
            "pages": [
                {"page_number": 1, "text": "Text unrelated to publication."},
                {"page_number": 2, "text": citation},
            ],
        }
        initial_response = {"title": "Example paper", "first_author": "A. Author"}
        unsupported_response = {
            "document_type": "journal article",
            "journal_issue_year": "1981",
            "journal_issue_line_ids": ["P1L1"],
            "online_publication_year": "",
            "online_publication_line_ids": [],
            "draft_year": "",
            "draft_line_ids": [],
            "arxiv_submission_line_ids": [],
        }
        supported_response = {
            **unsupported_response,
            "journal_issue_line_ids": ["P2L1"],
        }

        with (
            patch(
                "paper_organiser.analysis.extract_pdf_information",
                return_value=document,
            ),
            patch(
                "paper_organiser.analysis.ask_ollama",
                side_effect=[initial_response, unsupported_response, supported_response],
            ) as ask,
        ):
            result = analyse_pdf("example.pdf", max_pages=2)

        self.assertEqual(ask.call_count, 3)
        self.assertEqual(result["verification_pages_used"], 2)
        self.assertEqual(
            result["verification_attempts"],
            ["1 page(s): no usable year after evidence checks"],
        )
        verification = result["verification_response"]
        self.assertEqual(verification["journal_issue_year"], "1981")
        self.assertEqual(verification["journal_issue_line_ids"], ["P2L1"])
        self.assertEqual(verification["evidence"], citation)

    def test_ocr_fallback_keeps_identification_and_resolves_ocr_evidence(self):
        damaged_header = "Journal of Statistical Physics, Vol. 91, Nos. 5/6, 199H"
        ocr_header = "Journal of Statistical Physics, Vol. 91, Nos. 5/6, 1998"
        document = {
            "filename": "lindgren.pdf",
            "metadata": {},
            "pages": [{"page_number": 1, "text": damaged_header}],
        }
        initial = {
            "title": "Complexity of Two-Dimensional Patterns",
            "first_author": "Kristian Lindgren",
        }
        text_response = {
            "document_type": "journal article",
            "journal_issue_year": "1998",
            "journal_issue_line_ids": ["P1L1"],
            "online_publication_year": "",
            "online_publication_line_ids": [],
            "draft_year": "",
            "draft_line_ids": [],
            "arxiv_submission_line_ids": [],
        }

        with (
            patch(
                "paper_organiser.analysis.extract_pdf_information",
                return_value=document,
            ),
            patch(
                "paper_organiser.analysis.ocr_first_page",
                return_value=ocr_header,
            ) as ocr,
            patch(
                "paper_organiser.analysis.ask_ollama",
                side_effect=[initial, text_response, text_response.copy()],
            ) as ask,
        ):
            result = analyse_pdf(
                "lindgren.pdf", max_pages=1, ocr_tessdata_path="tessdata"
            )

        ocr.assert_called_once_with("lindgren.pdf", tessdata_path="tessdata")
        self.assertEqual(ask.call_count, 3)
        self.assertIn(damaged_header, ask.call_args_list[1].args[0])
        self.assertIn(f"P1L1 | {ocr_header}", ask.call_args_list[2].args[0])
        self.assertEqual(result["initial_response"], initial)
        self.assertEqual(result["verification_text_source"], "first-page OCR")
        self.assertEqual(result["verification_response"]["journal_issue_year"], "1998")
        self.assertEqual(result["verification_response"]["evidence"], ocr_header)
