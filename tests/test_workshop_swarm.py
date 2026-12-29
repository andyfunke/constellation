import tempfile
import unittest
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'))
import workshop


class WorkshopWorker(unittest.TestCase):
    def test_correction(self):
        with tempfile.TemporaryDirectory() as d, patch('swarm.invoke') as worker:
            folder = Path(d)
            q = dict(ticket='one',operator='janus.compare')
            worker.return_value = dict(ticket='one',value={'bad':True},next='ask',why='test')
            workshop.luna_exchange(folder,q)
            with self.assertRaises(ValueError):
                workshop.luna_exchange(folder,q)
            workshop.reject_file(folder,'one',0,'missing rivals')
            workshop.luna_exchange(folder,q)
            self.assertEqual(worker.call_args.args[1]['reason'],'missing rivals')
            self.assertEqual(worker.call_count,2)
