"""Tests for bill text extraction (PDF now, OCR when installed)."""

import importlib.util
import io
import unittest

from billing.bill_ocr import (
    OCRDependencyError,
    extract_bill_text,
    extract_pdf_text,
    find_tesseract,
    ocr_image,
    preprocess_image,
)


def _installed(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


BILL_LINES = [
    "MGVCL",
    "Consumer No: 1234567890",
    "Bill Month: Jan-2026",
    "Sanctioned Load: 7.00 kW",
    "Units Consumed: 379.25",
    "Fixed Charges: 70.00",
    "Total Bill Amount: 3078.38",
]


class TestPdfExtraction(unittest.TestCase):
    @unittest.skipUnless(
        _installed("reportlab") and _installed("pdfplumber"),
        "reportlab/pdfplumber not installed",
    )
    def test_pdf_round_trip(self):
        from reportlab.pdfgen import canvas

        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer)
        y = 800
        for line in BILL_LINES:
            pdf.drawString(40, y, line)
            y -= 18
        pdf.save()

        text = extract_pdf_text(buffer.getvalue())
        self.assertIn("Units Consumed: 379.25", text)
        from billing.bill_parser import parse_mgvcl_bill_text

        parsed = parse_mgvcl_bill_text(text)
        self.assertAlmostEqual(parsed.bill.units_consumed_kwh, 379.25)
        self.assertAlmostEqual(parsed.bill.sanctioned_load_kw, 7.0)

    def test_unsupported_extension(self):
        with self.assertRaises(ValueError):
            extract_bill_text(b"data", "bill.txt")


class TestPreprocessing(unittest.TestCase):
    @unittest.skipUnless(
        _installed("cv2") and _installed("PIL"), "opencv/Pillow not installed"
    )
    def test_preprocess_returns_png(self):
        from PIL import Image, ImageDraw

        image = Image.new("RGB", (400, 200), "white")
        ImageDraw.Draw(image).text((10, 10), "MGVCL Units Consumed 379.25", fill="black")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")

        output = preprocess_image(buffer.getvalue())
        self.assertTrue(output.startswith(b"\x89PNG"))

    def test_corrupt_image_rejected(self):
        if not _installed("cv2"):
            self.skipTest("opencv not installed")
        with self.assertRaises(ValueError):
            preprocess_image(b"not an image")


class TestOcrDependency(unittest.TestCase):
    @unittest.skipIf(_installed("pytesseract"), "pytesseract is installed")
    def test_photo_ocr_without_stack_raises_helpfully(self):
        with self.assertRaises(OCRDependencyError) as context:
            ocr_image(b"not-an-image")
        self.assertIn("Tesseract", str(context.exception))


class TestPhotoOcr(unittest.TestCase):
    @unittest.skipUnless(
        _installed("pytesseract") and _installed("PIL") and find_tesseract(),
        "Tesseract OCR stack not installed",
    )
    def test_ocr_reads_generated_bill_image(self):
        from PIL import Image, ImageDraw, ImageFont

        image = Image.new("RGB", (1200, 320), "white")
        draw = ImageDraw.Draw(image)
        font = None
        for path in (
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ):
            try:
                font = ImageFont.truetype(path, 40)
                break
            except OSError:
                continue
        if font is None:
            self.skipTest("no scalable font available for the OCR fixture")
        draw.text((30, 30), "MGVCL Bill", fill="black", font=font)
        draw.text((30, 110), "Units Consumed: 379.25", fill="black", font=font)
        draw.text((30, 190), "Sanctioned Load: 7.00 kW", fill="black", font=font)

        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        text, confidence = ocr_image(buffer.getvalue())

        self.assertIn("379", text.replace(",", ""))
        self.assertIsNotNone(confidence)
        self.assertGreater(confidence, 0.5)


if __name__ == "__main__":
    unittest.main()
