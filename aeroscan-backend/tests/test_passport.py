"""Offline checks using fabricated field values and the Stage 2 TD3 generator."""
import unittest
from datetime import date

from test_scan import passport

from app.documents.passport.comparisons import compare_name, compare_nationality, compare_personal_number
from app.documents.passport.handler import PassportHandler
from app.documents.passport.schema import DocumentExtraction
from app.evidence import Status
from app.schemas.response_adapter import _passport_validation


def review(**changes):
    values = passport()
    second = values["mrz_line2"]
    # Issuer stays ZZZ, while the holder's printed nationality and MRZ are independent.
    values.update(viz_nationality="INDIAN", mrz_line2=second[:10] + "IND" + second[13:])
    values.update(changes)
    handler = PassportHandler()
    document = handler.normalize(DocumentExtraction(**values))
    return handler.validate(document, reference_date=date(2035, 12, 31)).details


class PassportValidationTests(unittest.TestCase):
    def test_blank_fields_and_verbatim_names(self):
        raw = DocumentExtraction(viz_last_name="  García  ", viz_nationality=" ", viz_personal_number="")
        self.assertEqual(raw.viz_last_name, "  García  ")
        self.assertIsNone(raw.viz_nationality)
        self.assertIsNone(raw.viz_personal_number)

    def test_names(self):
        for printed, decoded in [
            ("Synthetic", "SYNTHETIC"), ("   Jean–Luc  André  ", "JEAN<LUC<ANDRE"),
            ("O’Neil", "ONEIL"), ("D'Angelo", "DANGELO"), ("A.B.", "AB"),
            ("van,  TEST", "VAN<TEST"), ("AL<FA", "AL FA"), ("Müller", "MUELLER"),
            ("Müller", "MULLER"), ("Ægir", "AEGIR"), ("Groß", "GROSS"),
            ("Łąka", "LAKA"), ("Peña", "PENXXA"), ("Søren", "SOEREN"),
        ]:
            with self.subTest(printed=printed):
                self.assertEqual(compare_name("last_name", printed, decoded, False).status, Status.PASS)

    def test_no_fuzzy_or_unsupported_matches(self):
        for printed, decoded, expected in [
            ("Tester", "TESTERX", Status.FAIL), ("Ann A", "ANNA", Status.FAIL),
            ("Ann", "ANA", Status.FAIL), ("John", "JOHNSON", Status.FAIL),
            ("ΑΛΦΑ", "ALFA", Status.INCONCLUSIVE), ("Ø", "O", Status.INCONCLUSIVE),
            (None, "TEST", Status.INCONCLUSIVE), ("TEST", "", Status.INCONCLUSIVE),
        ]:
            self.assertEqual(compare_name("first_name", printed, decoded, False).status, expected)

    def test_truncation_and_exact_fit(self):
        given = "A" * 28
        line = "P<ZZZSYNTHETIC<<" + given
        result = review(mrz_line1=line, viz_first_name=given + "B")
        self.assertEqual(result.fields["first_name"].code, "POSSIBLE_TRUNCATION")
        self.assertEqual(result.fields["last_name"].status, Status.PASS)
        self.assertEqual(result.overall, Status.INCONCLUSIVE)
        self.assertEqual(review(mrz_line1=line, viz_first_name=given).overall, Status.PASS)
        long_name = review(mrz_line1="P<ZZZ" + "A" * 36 + "<<E", viz_last_name="A" * 40)
        self.assertEqual(long_name.fields["last_name"].status, Status.INCONCLUSIVE)
        self.assertEqual(long_name.fields["first_name"].status, Status.INCONCLUSIVE)

    def test_nationality_codes(self):
        for label, code, expected in [
            (" indiaN ", "IND", Status.PASS), ("ind", "IND", Status.PASS),
            ("German", "D<<", Status.PASS), ("INDIAN", "USA", Status.FAIL),
            ("ZZZ", "ZZZ", Status.INCONCLUSIVE), ("Unknown", "XXX", Status.INCONCLUSIVE),
            ("IND", "<<<", Status.INCONCLUSIVE), ("UNSUPPORTED", "IND", Status.INCONCLUSIVE),
        ]:
            self.assertEqual(compare_nationality(label, code).status, expected)
        self.assertEqual(review().overall, Status.PASS)
        self.assertEqual(review(viz_nationality=None).overall, Status.INCONCLUSIVE)
        self.assertEqual(review(viz_nationality=None, viz_last_name="OTHER").overall, Status.FAIL)

    def test_optional_personal_number(self):
        for printed, decoded, status in [
            ("", "", Status.NOT_APPLICABLE), (" X-001 ", "X001", Status.PASS),
            ("X002", "X001", Status.FAIL), (None, "X001", Status.INCONCLUSIVE),
            ("X001", "", Status.INCONCLUSIVE),
        ]:
            self.assertEqual(compare_personal_number(printed, decoded).status, status)
        self.assertEqual(review(viz_personal_number="X001").overall, Status.INCONCLUSIVE)

    def test_expiry_boundaries_and_ambiguity(self):
        for full, short, expected in [
            ("2035-12-30", "351230", "EXPIRED"), ("2035-12-31", "351231", "NOT_EXPIRED"),
            ("2036-01-01", "360101", "NOT_EXPIRED"), ("1935-12-31", "351231", "EXPIRED"),
            (None, "351231", "INCONCLUSIVE"), (None, None, "INCONCLUSIVE"),
            ("2035-02-29", None, "INCONCLUSIVE"),
        ]:
            with self.subTest(full=full):
                result = review(viz_expiry_full=full, viz_expiry=short)
                self.assertEqual(_passport_validation(result).expiration, expected)

    def test_leap_and_invalid_calendar_dates(self):
        for value, status in [
            ("1900-02-29", Status.FAIL), ("2000-02-29", Status.PASS),
            ("000229", Status.INCONCLUSIVE), ("240229", Status.PASS),
            ("230229", Status.FAIL), ("240431", Status.FAIL), ("241300", Status.FAIL),
            (None, Status.INCONCLUSIVE), ("24<<<<", Status.INCONCLUSIVE),
        ]:
            checks = review(viz_issue_date=value).dates.checks
            self.assertEqual(checks["issue_calendar"].status, status)
        raw = passport(dob="230229")
        checks = review(**raw)
        self.assertEqual(checks.checksum.status, Status.PASS)
        self.assertEqual(checks.dates.checks["mrz_birth_calendar"].status, Status.FAIL)

    def test_ordering_without_age_or_validity_cutoffs(self):
        future = review(viz_dob_full="2100-01-01", viz_issue_date="2036-03-01", viz_expiry_full="2035-12-31")
        for key in ("birth_not_future", "issue_not_future", "issue_after_birth", "expiry_after_issue"):
            self.assertEqual(future.dates.checks[key].status, Status.FAIL)
        old = review(viz_dob_full="1800-01-01", viz_issue_date="1800-01-01", viz_expiry_full="2135-12-31")
        self.assertEqual(old.dates.checks["issue_after_birth"].status, Status.PASS)
        self.assertEqual(old.dates.checks["expiry_after_issue"].status, Status.PASS)
        self.assertEqual(review().dates.checks["birth_not_future"].status, Status.INCONCLUSIVE)

    def test_expiration_independent_of_mrz(self):
        for line, status in [("wrong", Status.FAIL), (None, Status.INCONCLUSIVE)]:
            checks = review(mrz_line1=line, viz_expiry_full="1935-12-31")
            self.assertEqual(checks.structure.status, status)
            self.assertEqual(checks.checksum.status, Status.NOT_RUN)
            self.assertEqual(checks.dates.expiration.status, Status.FAIL)
        line = passport()["mrz_line2"]
        checks = review(mrz_line2=line[:-1] + str((int(line[-1]) + 1) % 10),
                        viz_expiry_full="2036-01-01", viz_expiry="360101")
        self.assertEqual(checks.dates.expiration.status, Status.PASS)
        self.assertEqual(checks.checksum.status, Status.FAIL)
        self.assertEqual(checks.fields["expiry"].status, Status.FAIL)


    def test_full_printed_date_and_conflicting_readings(self):
        result = review(viz_expiry=None, viz_expiry_full="2035-12-31")
        self.assertEqual(result.fields["expiry"].status, Status.PASS)
        self.assertIsNone(result.legacy_fields["expiry"])
        result = review(viz_expiry_full="2036-12-31")
        self.assertEqual(result.overall, Status.INCONCLUSIVE)
        self.assertEqual(result.fields["expiry"].code, "PRINTED_DATES_CONFLICT")
        self.assertEqual(result.dates.expiration.status, Status.INCONCLUSIVE)
        self.assertTrue(result.legacy_fields["expiry"])

    def test_all_eight_fields_and_optional_disagreement(self):
        line = passport()["mrz_line2"]
        line = line[:10] + "IND" + line[13:28] + "AB123".ljust(14, "<") + line[42:]
        match = review(mrz_line2=line, viz_personal_number="ab-123")
        self.assertEqual(len(match.fields), 8)
        self.assertEqual({entry.status for entry in match.fields.values()}, {Status.PASS})
        self.assertEqual(review(mrz_line2=line, viz_personal_number="AB124").overall, Status.FAIL)
        self.assertEqual(review(mrz_line2=line).overall, Status.INCONCLUSIVE)
