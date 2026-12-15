import unittest
from unittest.mock import Mock
from window_safety import WindowTrace, effective_pin

class WindowSafetyTests(unittest.TestCase):
    def test_pin_policy(self):
        for pin in (False, True):
            self.assertEqual(effective_pin(pin, False), pin)
            self.assertFalse(effective_pin(pin, True))
    def test_deduplicate_and_bound(self):
        logger=Mock(); t=WindowTrace('main',limit=2,logger=logger)
        self.assertTrue(t.observe('map','normal'))
        self.assertFalse(t.observe('map','normal'))
        self.assertTrue(t.observe('unmap','iconic'))
        self.assertFalse(t.observe('map','normal'))
        self.assertEqual(logger.info.call_count,3)
    def test_trace_independent(self):
        a=WindowTrace('main',logger=Mock()); b=WindowTrace('compact',logger=Mock())
        self.assertTrue(a.observe('map','normal'));self.assertTrue(b.observe('map','normal'))
