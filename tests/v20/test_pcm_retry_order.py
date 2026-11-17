"""The child may retry a starving source as soon as its None reply arrives."""
import os
os.environ.setdefault('PYQTGRAPH_QT_LIB','PySide6')
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from monitor.v20.app import OutputWorker

class StarvingSource:
    def try_codes(self,*args):return None

class RetryOrderTests(unittest.TestCase):
    def test_retry_during_reply_publication_is_queued_and_keeps_its_credit(self):
        event=dict(type='pcm_request',session=7,start=0,end=480)
        executor=Mock()
        owner=SimpleNamespace(running=True,_pcm_sources={7:StarvingSource()},
            _pcm_prepared={7},_pcm_pending={(7,0)},_pcm_executor=executor,error_occurred=Mock())
        owner._produce_pcm=lambda *args:None
        def publish(*args,**kwargs):
            # Synchronous callback forces the normally rare cross-thread order.
            OutputWorker._ipc_event(owner,backend,event.copy())
        backend=SimpleNamespace(submit=publish)
        OutputWorker._produce_pcm(owner,backend,event)
        owner.error_occurred.emit.assert_not_called()
        executor.submit.assert_called_once()
        self.assertIn((7,0),owner._pcm_pending)

if __name__=='__main__':unittest.main()
