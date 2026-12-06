
"""Tests for publication-year selection."""

import unittest

from paper_organiser.naming import select_year


class TestSelectYear(unittest.TestCase):

    def test_journal_year_takes_precedence(self):
        verification = {
            "journal_issue_year": "2020",
            "online_publication_year": "2019",
        }

        self.assertEqual(
            select_year(verification, arxiv_year=2018),
            ("2020", "Journal issue"),
        )

    def test_online_year_takes_precedence(self):
        verification = {
            "online_publication_year": "2020",
        }

        self.assertEqual(
            select_year(verification, arxiv_year=2018),
            ("2020", "Online publication"),
        )

    def test_arxiv_preprint(self):
        verification = {
            "document_type": "arxiv preprint",
        }

        self.assertEqual(
            select_year(verification, arxiv_year=2011),
            ("2011", "arXiv original submission"),
        )

    def test_arxiv_year_not_used_for_journal_paper(self):
        verification = {
            "document_type": "journal article",
        }

        self.assertEqual(
            select_year(verification, arxiv_year=2011),
            ("", "Not established"),
        )

    def test_working_paper_unchanged(self):
        verification = {
            "document_type": "working paper",
            "draft_year": "2017",
        }

        self.assertEqual(
            select_year(verification),
            ("2017", "Working paper draft — check date"),
        )

    def test_selects_verified_conference_proceedings_year(self):
        verification = {
            "document_type": "conference paper",
            "journal_issue_year": "",
            "online_publication_year": "",
            "draft_year": "",
            "conference_proceedings_year": "2004",
        }

        self.assertEqual(
            select_year(verification),
            ("2004", "Conference proceedings"),
        )


if __name__ == "__main__":
    unittest.main()
