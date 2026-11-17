"""Detached installer commit and full-cache rollback; no hardware calls."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from tools.install_wav_copy_v20 import JOB


class InstallJobTests(unittest.TestCase):
    def exercise(self,commit=True,fail_upload=False,variant="chunk-copy"):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)/'job';folder.mkdir();root=Path(d)/'app';(root/'sketch').mkdir(parents=True)
            main='sketch/sketch.ino' if variant=='rate-22' else 'sketch/benchmark_protocol.h' if variant=='ping-words' else 'sketch/wav.h'
            helper='sketch/frame_copy.h' if variant=='rate-22' else 'sketch/ping_words.h' if variant=='ping-words' else 'sketch/pcm_copy.h'
            (root/main).write_bytes(b'old');(root/'sketch/wav_dma.h').write_bytes(b'dma')
            (root/'.cache/sketch').mkdir(parents=True);binary=root/'.cache/sketch/sketch.ino.bin';binary.write_bytes(b'old-bin')
            (root/'.cache/keep').write_bytes(b'cache-metadata');relay=Path(d)/'relay';relay.write_bytes(b'relay')
            sha=lambda b:hashlib.sha256(b).hexdigest()
            old={main:sha(b'old'),'sketch/wav_dma.h':sha(b'dma')}
            if variant=='rate-22':
                for n in ('native_profiles.h','high_rate_profile.h','sample_packing.h'):
                    (root/'sketch'/n).write_bytes(b'header');old['sketch/'+n]=sha(b'header')
            new=dict(old,**{main:sha(b'new'),helper:sha(b'copy')})
            if variant=='rate-22':
                for n in ('native_profiles.h','high_rate_profile.h','sample_packing.h'):new['sketch/'+n]=sha(b'new-header')
                new['sketch/pack8.h']=sha(b'pack')
            if variant=='chunk-copy':new['sketch/wav_dma.h']=sha(b'dma-new')
            archive=folder/'candidate.zip'
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr(main,b'new');z.writestr(helper,b'copy')
                if variant=='chunk-copy':z.writestr('sketch/wav_dma.h',b'dma-new')
                if variant=='rate-22':
                    for n in ('native_profiles.h','high_rate_profile.h','sample_packing.h'):z.writestr('sketch/'+n,b'new-header')
                    z.writestr('sketch/pack8.h',b'pack')
            governor=Path(d)/'gov';governor.write_text('performance')
            cfg=dict(variant=variant,baseline=dict(app_root=str(root),firmware=str(binary),relay_binary=str(relay),identity=dict(firmware_sha256=sha(b'old-bin'),relay_sha256=sha(b'relay')),relay={'Id':'relay-id'}),bsp={},old_sources=old,new_sources=new,changes=[n for n in new if old.get(n)!=new[n]],archive_sha256=sha(archive.read_bytes()),firmware_sha256=sha(b'new-bin'),boot=dict(chip='chip',reset_line=1,ready_line=2),governor='performance',governor_path=str(governor))
            if variant=='rate-22':
                (folder/'relay.bin').write_bytes(b'new-relay');cfg['paired_relay_sha256']=sha(b'new-relay')
            events=[];running=True;failed=False;clock=0
            def command(args,**kwargs):
                nonlocal running,failed
                events.append(args)
                if args[:2]==('docker','inspect'):return json.dumps([dict(State=dict(Running=running))])
                if args[:2]==('docker','stop'):running=False
                if args[:2]==('docker','start'):running=True
                if args[:2]==('du','-sb'):return '1000 cache'
                if args[:3]==('arduino-app-cli','app','start'):
                    self.assertFalse(running)
                    if fail_upload and not failed:failed=True;raise RuntimeError('injected upload failure')
                    binary.write_bytes(b'new-bin' if (root/main).read_bytes()==b'new' else b'old-bin')
                return ''
            def now():
                nonlocal clock
                clock+=31;return clock
            def sleep(_):
                if commit:(folder/'commit').touch()
            code=JOB.replace("'/home/arduino/ArduinoApps/scope-v20-20261031-225916'",repr(str(root))).replace("'/tmp/serialmonitor-v20-recovery.lock'",repr(str(Path(d)/'lock')))
            with patch('sys.argv',['job',str(folder),json.dumps(cfg)]),patch('subprocess.check_output',side_effect=command),patch('time.monotonic',side_effect=now),patch('time.sleep',side_effect=sleep):exec(code,{})
            result=json.loads((folder/'status.json').read_text())
            if commit and not fail_upload:
                self.assertTrue(result['committed']);self.assertEqual(binary.read_bytes(),b'new-bin')
                if variant=='rate-22':self.assertEqual(relay.read_bytes(),b'new-relay')
            else:
                self.assertFalse(result['committed']);self.assertEqual(binary.read_bytes(),b'old-bin')
                self.assertEqual(relay.read_bytes(),b'relay')
                self.assertEqual((root/main).read_bytes(),b'old');self.assertFalse((root/helper).exists())
                self.assertEqual((root/'.cache/keep').read_bytes(),b'cache-metadata')
            self.assertTrue(running)
            return result

    def test_verified_commit_keeps_new_pair(self):self.exercise()
    def test_missing_commit_restores_complete_original(self):self.exercise(commit=False)
    def test_upload_failure_restores_original(self):self.exercise(fail_upload=True)

    def test_ping_commit(self):self.exercise(variant="ping-words")
    def test_ping_rollback(self):self.exercise(variant="ping-words",commit=False)

    def test_paired_rate_commit(self):self.exercise(variant="rate-22")
    def test_paired_rate_rollback(self):self.exercise(variant="rate-22",commit=False)
    def test_paired_upload_failure(self):self.exercise(variant="rate-22",fail_upload=True)
