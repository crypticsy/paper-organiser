import unittest

from paper_organiser.analysis import supports_online_publication_year


class TestOnlinePublicationEvidence(unittest.TestCase):
    def test_accepts_explicit_publication_labels(self):
        for line in (
            "First published October 21, 2019.",
            "Published online: 21 October 2019",
        ):
            with self.subTest(line=line):
                self.assertTrue(supports_online_publication_year("2019", [line]))

    def test_rejects_unrelated_resolved_text(self):
        self.assertFalse(
            supports_online_publication_year("2020", ["of the physical system."])
        )

    def test_rejects_generic_publisher_date(self):
        line = "(Received 11 September 2020; accepted 31 March 2021; published 22 April 2021)"
        self.assertFalse(supports_online_publication_year("2021", [line]))

    def test_rejects_year_from_a_different_date_clause(self):
        line = "Published online 21 October 2019; issue date 5 November 2020"
        self.assertFalse(supports_online_publication_year("2020", [line]))
