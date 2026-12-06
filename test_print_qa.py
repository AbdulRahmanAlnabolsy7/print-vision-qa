import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageFilter

from generate_fixtures import poster
from print_qa import inspect

CLI = Path(__file__).with_name("print_qa.py")


class PrintQATest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def save(self, name, image, **kwargs):
        path = self.folder / name
        image.save(path, **kwargs)
        return path

    def cli(self, path, *opts):
        return subprocess.run([sys.executable, str(CLI), str(path), *opts],
                              capture_output=True, text=True, check=False)

    def test_sharp_poster_passes_and_cli_returns_report(self):
        p = self.save("clear.png", poster())
        result = self.cli(p, "--ppi", "75")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["pixels"], {"width": 900, "height": 1200})
        self.assertAlmostEqual(report["effective_ppi"], 76.2)
        self.assertEqual(report["review_reasons"], [])

    def test_blurred_poster_flags_pixel_derived_sharpness_not_metadata(self):
        sharp = self.save("a.png", poster())
        blur = self.save("b.png", poster().filter(ImageFilter.GaussianBlur(12)))
        self.assertGreater(inspect(sharp, ppi_target=75)["blur"]["laplacian_variance"], 45)
        result = self.cli(blur, "--ppi", "75")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["review_reasons"], ["low_edge_sharpness_review"])

    def test_square_small_file_flags_ratio_and_resolution(self):
        p = self.save("square.png", poster(500, 500))
        result = inspect(p)
        self.assertEqual(result["target"]["nominal_minimum_pixels"], {"width": 3543, "height": 4724})
        self.assertIn("below_target_resolution", result["review_reasons"])
        self.assertIn("aspect_ratio_mismatch", result["review_reasons"])

    def test_flat_art_is_inconclusive_not_called_blurry(self):
        p = self.save("flat.png", Image.new("L", (900, 1200), 125))
        result = inspect(p, ppi_target=75)
        self.assertEqual(result["blur"]["status"], "inconclusive")
        self.assertEqual(result["review_reasons"], ["low_contrast_blur_inconclusive"])

    def test_exif_orientation_is_normalized(self):
        rotated_pixels = poster().transpose(Image.Transpose.ROTATE_90)
        exif = Image.Exif()
        exif[274] = 6
        p = self.save("rotated.jpg", rotated_pixels, exif=exif, quality=96)
        result = inspect(p, ppi_target=75)
        self.assertEqual(result["pixels"], {"width": 900, "height": 1200})
        self.assertEqual(result["aspect_ratio_error_pct"], 0)

    def test_transparency_is_reported_not_silently_discarded(self):
        alpha = poster().convert("RGBA")
        alpha.putalpha(200)
        p = self.save("alpha.png", alpha)
        result = inspect(p, ppi_target=75)
        self.assertIn("transparency_present", result["review_reasons"])

    def test_invalid_input_stays_in_error_exit_class(self):
        p = self.folder / "bad.png"
        p.write_text("Not an image.")
        result = self.cli(p)
        self.assertEqual(result.returncode, 2)
        self.assertIn("Print Vision QA:", result.stderr)
        valid = self.save("valid.png", poster())
        result = self.cli(valid, "--ppi", "NaN")
        self.assertEqual(result.returncode, 2)
        self.assertIn("finite", result.stderr)


if __name__ == "__main__":
    unittest.main()
