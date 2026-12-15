import unittest
from unittest.mock import Mock
from types import SimpleNamespace
import performance as perf
from progress_ui import ProgressUI

class AdaptiveGaming(unittest.TestCase):
    def setUp(self):self.q=perf.AdaptiveQueue();self.p=perf.GAMING_POLICY
    def delay(self,**kw):return self.q.delay(self.p,**dict(dict(gaming=True,active=False,hidden=False,windows=False),**kw))
    def idle(self,n):
        for _ in range(n):self.q.observe(gaming=True,active=False,handled=False)
    def test_bounded_streak(self):
        self.idle(7);self.assertEqual(self.delay(hidden=True),750)
        self.idle(1);self.assertEqual(self.delay(hidden=True),2000)
        self.idle(100);self.assertEqual(self.q.idle_cycles,8)
    def test_windows_hotkey_cap(self):
        self.idle(8);self.assertEqual(self.delay(hidden=True,windows=True),1000)
    def test_visible_cap(self):
        self.idle(8);self.assertEqual(self.delay(),1000)
    def test_worker_resets(self):
        self.idle(8);self.assertEqual(self.delay(active=True),150);self.assertEqual(self.delay(),750)
    def test_handled_resets_even_if_queue_empty(self):
        self.idle(8);self.q.observe(gaming=True,active=False,handled=True);self.assertEqual(self.delay(),750)
    def test_worker_before_drain_resets(self):
        self.idle(8);self.q.observe(gaming=True,active=True,handled=False);self.assertEqual(self.delay(),750)
    def test_other_modes_unchanged(self):
        self.idle(8)
        for p in perf.POLICIES.values():self.assertEqual(self.q.delay(p,gaming=False,active=False,hidden=True,windows=False),p.idle_poll)
        self.q.observe(gaming=False,active=False,handled=False);self.assertEqual(self.q.idle_cycles,0)
    def test_no_extra_preferences(self):
        self.assertNotIn('idle_cycles',perf.preferences({'idle_cycles':8}))

class LogScheduler(unittest.TestCase):
    def setUp(self):
        self.a=ProgressUI();self.a.r=Mock();self.a.r.after.return_value='new';self.a._lv_id=None;self.a._lv_reads=0;self.a.logwatch=False;self.a.policy=perf.GAMING_POLICY;self.a.lvstatus=Mock()
    def test_no_idle_callbacks(self):
        self.a.schedule_log();self.a.lvtick();self.a.r.after.assert_not_called()
    def test_active_single_timer_and_pause(self):
        self.a.logwatch=True;self.a.schedule_log();self.a.r.after.assert_called_once_with(7500,self.a.lvtick)
        self.a.schedule_log();self.a.r.after_cancel.assert_called_once_with('new');self.a.pause_log();self.assertIsNone(self.a._lv_id);self.assertFalse(self.a.logwatch)
    def test_error_stops_monitor(self):
        self.a.logwatch=True;self.a.logtail=Mock();self.a.logtail.read.side_effect=OSError('fixture');self.a.logpath=Mock();self.a.current='["PoE 2","Standard","A"]';self.a.lvtick();self.assertFalse(self.a.logwatch);self.a.r.after.assert_not_called();self.assertEqual(self.a._lv_reads,1)
