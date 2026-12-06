
"""Tests for batch analysis and checkpoint preservation."""

import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from paper_organiser.batch import analyse_folder, file_digest


class TestSelectiveReanalysis(unittest.TestCase):

    def test_reanalyse_only_selected_paper(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)

            hardy = directory / "1104.2066v3.pdf"
            brunton = directory / "brunton-original.pdf"

            # The PDF contents are not parsed because analyse_pdf
            # is mocked. They only need stable file hashes.
            hardy.write_bytes(b"Hardy test PDF")
            brunton.write_bytes(b"Brunton test PDF")

            hardy_old = {
                "current_filename": hardy.name,
                "sha256": file_digest(hardy),
                "proposed_filename": "",
                "title": "Reformulating Quantum Theory",
                "year_source": "Not established",
                "status": "Publication year needs review",
                "analysis": None,
            }

            brunton_old = {
                "current_filename": brunton.name,
                "sha256": file_digest(brunton),
                "proposed_filename": "Brunton_2016_01.pdf",
                "title": "Discovering governing equations",
                "year_source": "Journal issue",
                "status": "Check evidence",
                "analysis": {"saved": True},
            }

            checkpoint_path = (
                directory / "paper_organiser_results.json"
            )

            checkpoint = {
                "settings": {
                    "directory": str(directory.resolve()),
                    "max_pages": 3,
                    "model": "qwen3:4b-instruct",
                    "timeout": 120,
                },
                "results": [hardy_old, brunton_old],
            }

            checkpoint_path.write_text(
                json.dumps(checkpoint),
                encoding="utf-8",
            )

            new_analysis = {
                "initial_response": {
                    "title": (
                        "Reformulating and Reconstructing "
                        "Quantum Theory"
                    ),
                    "first_author": "Lucien Hardy",
                },
                "verification_response": {
                    "document_type": "arxiv preprint",
                    "journal_issue_year": "",
                    "online_publication_year": "",
                    "draft_year": "",
                },
                "arxiv_identifier": "1104.2066",
                "arxiv_submission_year": 2011,
            }

            with patch(
                "paper_organiser.batch.analyse_pdf",
                return_value=new_analysis,
            ) as mocked_analysis:
                results = analyse_folder(
                    directory,
                    checkpoint_path=checkpoint_path,
                    reanalyse={hardy.name},
                )

            # Exactly one PDF should have been reanalysed.
            mocked_analysis.assert_called_once()
            self.assertEqual(
                mocked_analysis.call_args.args[0],
                hardy,
            )

            # Both papers must remain in the checkpoint.
            self.assertEqual(len(results), 2)

            by_name = {
                item["current_filename"]: item
                for item in results
            }

            self.assertEqual(len(by_name), 2)

            # The unselected paper must remain unchanged.
            self.assertEqual(
                by_name[brunton.name],
                brunton_old,
            )

            # Hardy's result must have been replaced.
            self.assertEqual(
                by_name[hardy.name]["proposed_filename"],
                "Hardy_2011_01.pdf",
            )

            # Check the saved JSON, not only the return value.
            saved = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )

            self.assertEqual(len(saved["results"]), 2)
            self.assertEqual(
                saved["results"],
                results,
            )


    def test_failed_reanalysis_preserves_successful_result(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)

            hardy = directory / "1104.2066v3.pdf"
            hardy.write_bytes(b"Hardy test PDF")

            previous = {
                "current_filename": hardy.name,
                "sha256": file_digest(hardy),
                "proposed_filename": "Hardy_2011_01.pdf",
                "title": (
                    "Reformulating and Reconstructing "
                    "Quantum Theory"
                ),
                "year_source": "arXiv original submission",
                "status": "Check evidence",
                "analysis": {"saved": True},
            }

            checkpoint_path = (
                directory / "paper_organiser_results.json"
            )

            checkpoint = {
                "settings": {
                    "directory": str(directory.resolve()),
                    "max_pages": 3,
                    "model": "qwen3:4b-instruct",
                    "timeout": 120,
                },
                "results": [previous],
            }

            checkpoint_path.write_text(
                json.dumps(checkpoint),
                encoding="utf-8",
            )

            # Simulate a completed but unsuccessful analysis.
            failed_analysis = {
                "initial_response": None,
                "verification_response": None,
                "arxiv_identifier": "1104.2066",
                "arxiv_submission_year": 2011,
            }

            with patch(
                "paper_organiser.batch.analyse_pdf",
                return_value=failed_analysis,
            ) as mocked_analysis:
                results = analyse_folder(
                    directory,
                    checkpoint_path=checkpoint_path,
                    reanalyse={hardy.name},
                )

            mocked_analysis.assert_called_once()

            # The successful previous result must survive.
            self.assertEqual(results, [previous])

            saved = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )

            self.assertEqual(
                saved["results"],
                [previous],
            )

    def test_proposes_arxiv_year_for_review_when_verification_fails(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        from paper_organiser.batch import analyse_folder

        analysis = {
            "initial_response": {
                "title": "Characterizing Time Series via Complexity-Entropy Curves",
                "first_author": "Haroldo V. Ribeiro",
            },
            "verification_response": None,
            "verification_attempts": [
                "1 page(s): invalid evidence references: Invalid evidence line ID: 'P1L99'"
            ],
            "arxiv_identifier": "1705.04779",
            "arxiv_submission_year": 2017,
            "arxiv_stamp": "arXiv:1705.04779v1  [physics.data-an]  13 May 2017",
        }

        with TemporaryDirectory() as folder:
            pdf = Path(folder) / "1705.04779.pdf"
            pdf.write_bytes(b"test PDF")
            with patch(
                "paper_organiser.batch.analyse_pdf", return_value=analysis
            ):
                result, = analyse_folder(folder)

        self.assertEqual(result["proposed_filename"], "Ribeiro_2017_01.pdf")
        self.assertEqual(result["year_source"], "arXiv original submission")
        self.assertEqual(result["status"], "Year verification failed")
        self.assertEqual(result["analysis"]["arxiv_stamp"], analysis["arxiv_stamp"])



if __name__ == "__main__":
    unittest.main()
