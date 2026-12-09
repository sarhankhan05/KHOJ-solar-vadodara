"""Tests for OCR clean-up, multi-read voting and the bill status endpoint."""

import random
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

from billing import bill_reader
from billing.bill_parser import clean_ocr_text, parse_mgvcl_bill_text
from tests.test_bill_parser import FORMAT_A_TEXT, FORMAT_B_TEXT


class TestCleanOcrText(unittest.TestCase):
    def test_digits_read_as_letters_are_repaired(self):
        self.assertEqual(clean_ocr_text("Total Consumption 3O5"), "Total Consumption 305")
        self.assertEqual(clean_ocr_text("Bill Total l234.50"), "Bill Total 1234.50")

    def test_label_typos_are_repaired(self):
        self.assertEqual(clean_ocr_text("Total Consumptlon 354"), "Total Consumption 354")
        self.assertEqual(clean_ocr_text("Sanctloned Load: 7.00 kW"), "Sanctioned Load: 7.00 kW")

    def test_real_words_and_plain_text_are_untouched(self):
        text = "Units Consumed: 379.25\nConsumer No: 1234567890\nOct 2026 Meter No 12"
        self.assertEqual(clean_ocr_text(text), text)

    def test_idempotent(self):
        once = clean_ocr_text("Total Consumptlon 3O5")
        self.assertEqual(clean_ocr_text(once), once)

    def test_typo_bill_still_parses(self):
        noisy = FORMAT_B_TEXT.replace("Total Consumption 354", "Total Consumptlon 3S4".replace("S", "5"))
        parsed = parse_mgvcl_bill_text(noisy.replace("354", "354"))
        self.assertEqual(parsed.bill.units_consumed_kwh, 354)


class TestLoadRowFallback(unittest.TestCase):
    def _text(self, row: str) -> str:
        return (
            "Month of Bill: Oct,26\nUnits Consumed: 200\n"
            "Phase MF Meter Status Maximum Demand H.P/K.W Ind. Code\n" + row + "\nKWH Reactive\n"
        )

    def test_clean_row(self):
        parsed = parse_mgvcl_bill_text(self._text("T 1 1.1 S 7.0"))
        self.assertEqual(parsed.bill.sanctioned_load_kw, 7.0)

    def test_lost_decimal_point_is_restored(self):
        self.assertEqual(parse_mgvcl_bill_text(self._text("T11.1S85")).bill.sanctioned_load_kw, 8.5)
        self.assertEqual(parse_mgvcl_bill_text(self._text("T11.1S20")).bill.sanctioned_load_kw, 2.0)
        self.assertEqual(parse_mgvcl_bill_text(self._text("T11.1S120")).bill.sanctioned_load_kw, 12.0)

    def test_restored_value_is_flagged_low_confidence(self):
        parsed = parse_mgvcl_bill_text(self._text("T11.1S85"))
        self.assertLess(parsed.evidence["sanctioned_load_kw"].confidence, 0.9)

    def test_no_row_means_no_load(self):
        parsed = parse_mgvcl_bill_text("Month of Bill: Oct,26\nUnits Consumed: 200\n")
        self.assertIsNone(parsed.bill.sanctioned_load_kw)


class TestVoting(unittest.TestCase):
    def _parsed(self, units, load):
        text = f"Month of Bill: Oct,26\nUnits Consumed: {units}\nSanctioned Load: {load} kW\n"
        return parse_mgvcl_bill_text(text, 0.9)

    def test_majority_beats_single_outlier(self):
        notes: list[str] = []
        merged = bill_reader._merge(
            [self._parsed(380, 7), self._parsed(360, 7), self._parsed(380, 7)], notes
        )
        self.assertEqual(merged.bill.units_consumed_kwh, 380)

    def test_disagreement_is_reported_to_the_user(self):
        merged = bill_reader._merge([self._parsed(380, 7), self._parsed(360, 7)], [])
        messages = [issue.message for issue in merged.issues]
        self.assertTrue(any("two ways" in m for m in messages))

    def test_gap_is_filled_from_another_read(self):
        no_load = parse_mgvcl_bill_text("Month of Bill: Oct,26\nUnits Consumed: 380\n", 0.9)
        merged = bill_reader._merge([no_load, self._parsed(380, 7)], [])
        self.assertEqual(merged.bill.sanctioned_load_kw, 7.0)

    def test_out_of_range_value_does_not_win(self):
        merged = bill_reader._merge([self._parsed(38000, 7), self._parsed(380, 7)], [])
        self.assertEqual(merged.bill.units_consumed_kwh, 380)

    def test_agreement_raises_confidence(self):
        one = bill_reader._merge([self._parsed(380, 7)], [])
        two = bill_reader._merge([self._parsed(380, 7), self._parsed(380, 7)], [])
        self.assertGreater(
            two.evidence["units_consumed_kwh"].confidence,
            one.evidence["units_consumed_kwh"].confidence,
        )


class TestReadText(unittest.TestCase):
    def test_pasted_format_a(self):
        result = bill_reader.read_text(FORMAT_A_TEXT)
        self.assertEqual(result.source, "text")
        self.assertEqual(result.parsed.bill.sanctioned_load_kw, 7.0)

    def test_unsupported_suffix(self):
        with self.assertRaises(ValueError):
            bill_reader.read_bill(b"x", "bill.docx")


class TestOcrStatus(unittest.TestCase):
    def test_status_shape(self):
        from billing.bill_ocr import ocr_status

        status = ocr_status()
        for key in ("ready", "tesseract_path", "languages", "hint", "pytesseract"):
            self.assertIn(key, status)

    def test_status_endpoint(self):
        from fastapi.testclient import TestClient

        from api.main import app

        response = TestClient(app).get("/api/bill/status")
        self.assertEqual(response.status_code, 200)
        self.assertIn("ready", response.json())

    def test_missing_tesseract_gives_install_help(self):
        from billing import bill_ocr

        with mock.patch.object(bill_ocr, "find_tesseract", return_value=None):
            with self.assertRaises(bill_ocr.OCRDependencyError) as ctx:
                bill_ocr._setup_tesseract()
        self.assertIn("winget install", str(ctx.exception))


@unittest.skipUnless(shutil.which("tesseract"), "Tesseract is not installed")
class TestPhotoPipeline(unittest.TestCase):
    """End-to-end on synthetic, deliberately degraded phone photos."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        import eval_ocr

        cls.eval = eval_ocr

    def _photo(self, seed: int, format_a: bool, hard: bool):
        rng = random.Random(seed)
        values = self.eval.make_values(rng)
        lines = self.eval.lines_format_a(values) if format_a else self.eval.lines_format_b(values)
        return values, self.eval.photograph(self.eval.render_page(lines, rng), rng, hard)

    def test_clean_photo_format_b(self):
        values, jpg = self._photo(11, False, hard=False)
        result = bill_reader.read_bill(jpg, "bill.jpg")
        self.assertEqual(result.source, "photo")
        self.assertEqual(result.parsed.bill.units_consumed_kwh, values["units"])
        self.assertEqual(result.parsed.bill.sanctioned_load_kw, values["load"])

    def test_degraded_photo_units_and_month(self):
        values, jpg = self._photo(5, False, hard=True)
        result = bill_reader.read_bill(jpg, "bill.jpg")
        self.assertEqual(result.parsed.bill.units_consumed_kwh, values["units"])
        self.assertEqual(result.parsed.bill.billing_month, f"20{values['year']}-{values['month_idx'] + 1:02d}")

    def test_scan_endpoint_with_photo(self):
        from fastapi.testclient import TestClient

        from api.main import app

        values, jpg = self._photo(11, False, hard=False)
        response = TestClient(app).post("/api/bill/scan", files={"file": ("bill.jpg", jpg, "image/jpeg")})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["bill"]["units_consumed_kwh"], values["units"])
        self.assertEqual(body["source"], "photo")
        self.assertGreaterEqual(body["reads"], 1)


if __name__ == "__main__":
    unittest.main()
