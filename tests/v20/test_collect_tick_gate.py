import queue
import unittest
from monitor.v20.io.receiver_process import _CollectTickGate


class GateTests(unittest.TestCase):
    def test_pending_credit_and_pcm_drained_at_deadline(self):
        now=[0.]
        credits=queue.Queue();pcm=queue.Queue();seen=[]
        def tick(check):
            self.assertFalse(check)
            for name,q in (('credit',credits),('pcm',pcm)):
                while True:
                    try:seen.append((name,q.get_nowait(),now[0]))
                    except queue.Empty:break
        gate=_CollectTickGate(tick,lambda:now[0])
        gate();credits.put(7);pcm.put('audio')
        for step in range(1,10):
            now[0]=step*.0001;gate()
            self.assertEqual(seen,[])
        now[0]=.001;gate()
        self.assertEqual(seen,[('credit',7,.001),('pcm','audio',.001)])
        self.assertTrue(credits.empty() and pcm.empty())
        gate();self.assertEqual(len(seen),2)
        now[0]=.002;credits.put(8);pcm.put('next');gate()
        self.assertEqual([row[:2] for row in seen[-2:]],[('credit',8),('pcm','next')])

    def test_first_collect_polls_immediately_and_forwards_failure(self):
        calls=[]
        def tick(check):
            calls.append(check)
            raise RuntimeError('failed')
        with self.assertRaisesRegex(RuntimeError,'failed'):
            _CollectTickGate(tick,lambda:0.)()
        self.assertEqual(calls,[False])

if __name__=='__main__':unittest.main()
