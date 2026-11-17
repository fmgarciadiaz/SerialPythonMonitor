"""Storage delays/failures must happen before a streaming connection opens."""
import json,queue,tempfile,unittest
from pathlib import Path
from threading import Event
from unittest.mock import Mock,patch
from monitor.v20.io.receiver_process import receiver_main
from monitor.v20.io.receiver_lifecycle import ReceiverLifecycle
from monitor.v20.io.device_snapshot import DeviceIdentity,Observation
from monitor.v20.receiver.unoq_acquisition import Configuration
from monitor.v20.receiver.unoq_generator import GeneratorConfig
from monitor.v20.receiver.unoq_wav import State

class LocalQueue(queue.Queue):
    def cancel_join_thread(self):pass

class StartupPreparationTests(unittest.TestCase):
    def test_journal_error_never_opens_connection(self):
        factory=Mock();terminal=Mock()
        options=dict(mode=0,r4_port=None,config=Configuration(),startup_gui_ack=False,
                     connection_factory=factory,capture_lifecycle=True,port='fake')
        with patch.object(ReceiverLifecycle,'prepare_journal',side_effect=OSError('storage blocked')):
            receiver_main(options,LocalQueue(),LocalQueue(),LocalQueue(),LocalQueue(),terminal,Event())
        factory.assert_not_called()
        result=terminal.send.call_args.args[0]
        self.assertFalse(result['shutdown_confirmed']);self.assertIn('storage blocked',result['error'])
    def test_prepared_journal_has_no_baseline_claim_and_is_reused(self):
        with tempfile.TemporaryDirectory() as folder:
            path=ReceiverLifecycle.prepare_journal(folder)
            self.assertEqual(json.loads(path.read_text()),dict(state='awaiting_baseline',hardware_restored=False))
            identity=DeviceIdentity('fake','scope-v20','a'*64,'b'*64)
            observed=Observation(identity,Configuration(14,40000),GeneratorConfig(enabled=0),False,State.IDLE)
            life=ReceiverLifecycle(None,identity.__dict__,folder,journal_path=path)
            with patch.object(life,'_query',return_value=observed),patch.object(ReceiverLifecycle,'prepare_journal') as prepare:
                life.capture();prepare.assert_not_called()
            self.assertEqual(life.path,path)
            self.assertEqual(json.loads(path.read_text())['state'],'captured')
            self.assertEqual(len(list(Path(folder).glob('session_*.json'))),1)

if __name__=='__main__':unittest.main()
