import unittest

from ocr_region_window import _drag_to_region, _format_region_status


class DragToRegionTests(unittest.TestCase):
    """Pure geometry/math, no Tkinter widgets touched -- safely
    unit-testable without a display, same rationale as
    craft_suggestion_window._format_mod's tests."""

    def test_converts_a_clean_drag_to_fractions(self):
        region = _drag_to_region(10, 20, 110, 220, display_width=200, display_height=400)
        self.assertEqual(region, (0.05, 0.05, 0.55, 0.55))

    def test_handles_a_drag_in_any_direction(self):
        # Dragging from bottom-right to top-left must give the same
        # normalized rectangle as the "natural" top-left to bottom-right
        # drag -- sorted(), not raw (x0, x1)/(y0, y1) order.
        forward = _drag_to_region(10, 20, 110, 220, display_width=200, display_height=400)
        backward = _drag_to_region(110, 220, 10, 20, display_width=200, display_height=400)
        self.assertEqual(forward, backward)

    def test_clamps_a_drag_that_overshoots_the_canvas(self):
        region = _drag_to_region(-50, -50, 300, 500, display_width=200, display_height=400)
        self.assertEqual(region, (0.0, 0.0, 1.0, 1.0))

    def test_a_tiny_drag_is_treated_as_an_accidental_click(self):
        # A couple of pixels of jitter on a plain click shouldn't be
        # saved as a near-zero-size "region".
        region = _drag_to_region(50, 50, 51, 51, display_width=200, display_height=400)
        self.assertIsNone(region)

    def test_exactly_at_the_minimum_drag_size_is_accepted(self):
        region = _drag_to_region(50, 50, 54, 54, display_width=200, display_height=400, min_drag_px=4)
        self.assertIsNotNone(region)

    def test_zero_size_display_is_handled_without_raising(self):
        self.assertIsNone(_drag_to_region(0, 0, 10, 10, display_width=0, display_height=0))


class FormatRegionStatusTests(unittest.TestCase):
    def test_no_region_reports_whole_image(self):
        text = _format_region_status(None)
        self.assertIn("imagem inteira", text)

    def test_region_reports_each_fraction_as_a_percentage(self):
        text = _format_region_status((0.1, 0.2, 0.9, 0.8))
        self.assertIn("10.0%", text)
        self.assertIn("20.0%", text)
        self.assertIn("90.0%", text)
        self.assertIn("80.0%", text)


if __name__ == "__main__":
    unittest.main()
