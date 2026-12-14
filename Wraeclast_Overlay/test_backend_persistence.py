import tempfile,unittest,json
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import Mock
from economy_backend import UpstreamPause
import datahub
class PersistentPause(unittest.TestCase):
    def test_restart_respects_pause(self):
        with tempfile.TemporaryDirectory() as d:
            state=Path(d)/'pause.json';clock=Mock(return_value=1);wall=Mock(return_value=10000)
            fetch=Mock(side_effect=HTTPError('https://example.test',429,'rate',{'Retry-After':'7200'},None));g=UpstreamPause(fetch,clock,state,wall)
            with self.assertRaises(HTTPError) as ctx:g('a',{})
            ctx.exception.close();self.assertEqual(json.loads(state.read_text())['resume_at'],17200)
            clock.return_value=10;wall.return_value=11000;fetch=Mock(return_value=({'ok':True},{}));g=UpstreamPause(fetch,clock,state,wall)
            with self.assertRaises(HTTPError) as ctx:g('b',{})
            ctx.exception.close();fetch.assert_not_called();clock.return_value=6211;self.assertEqual(g('b',{})[0],{'ok':True})
    def test_corrupt_state_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'pause.json';p.write_text('{"schema":1,"resume_at":NaN}')
            with self.assertRaises(RuntimeError):UpstreamPause(state=p)
    def test_nonfinite_retry_after(self):
        for val in ('inf','NaN','-inf'):self.assertEqual(datahub.retry_after(val),0)
