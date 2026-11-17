import unittest
from tools.trial_higher_rates_v20 import profiles
from tools.trial_wav_current_v20 import trial
from monitor.v20.receiver import unoq_native as native
from monitor.v20.receiver.unoq_acquisition import Configuration
from experiments.v20.higher_rates.profile import CANDIDATES
from tempfile import TemporaryDirectory
from pathlib import Path

class HigherTrial(unittest.TestCase):
    def test_profiles_are_process_scoped_and_exact(self):
        original=native.PROFILES
        with self.assertRaisesRegex(RuntimeError,'probe'):
            with profiles():
                for bits,ticks,pairs in CANDIDATES:
                    c=Configuration(bits,160000000//ticks)
                    self.assertEqual((c.period,c.node_pairs,c.channels),(ticks,pairs,1))
                    self.assertEqual(c._native['queue_slots'],16 if bits==8 else 4)
                    self.assertTrue(c._native['optimized_transport'])
                raise RuntimeError('probe')
        self.assertIs(native.PROFILES,original)
    def test_margin15_profiles_are_exact_and_restore(self):
        from experiments.v20.higher_rates15.profile import CANDIDATES as rows
        original=native.PROFILES
        with profiles('higher-rates15'):
            for bits,ticks,pairs in rows:
                c=Configuration(bits,160000000//ticks)
                self.assertEqual((c.period,c.node_pairs,c.channels),(ticks,pairs,1))
                self.assertEqual(c._native['queue_slots'],4)
                self.assertTrue(c._native['optimized_transport'])
        self.assertIs(native.PROFILES,original)

    def test_radio_target_must_match_rf_before_hardware(self):
        def owner(*args):raise AssertionError('Hardware ownership reached')
        for target in (None,(12,160000000//134)):
            with self.subTest(target=target),TemporaryDirectory() as temp:
                result=trial('fake',None,Path(temp)/'trial',owner=owner,
                    validate=lambda *_:dict(variant='higher-rates15',paired_relay=True),
                    rf_cases=((10,160000000//104,20),),radio_after_rf=True,radio_target=target)
            self.assertFalse(result['ok'])
            self.assertIn('RADIO target',result['error'])

    def test_unlisted_rf_case_rejected_before_owner(self):
        def owner(*args):raise AssertionError('Hardware ownership reached')
        with TemporaryDirectory() as temp:
            r=trial('fake',None,Path(temp)/'trial',owner=owner,
                validate=lambda *_:dict(variant='higher-rates',paired_relay=True),
                rf_cases=((8,9999999,20),))
        self.assertFalse(r['ok'])
        self.assertIn('Unsupported private RF cases',r['error'])
