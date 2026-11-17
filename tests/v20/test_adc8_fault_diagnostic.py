import unittest
from pathlib import Path
from experiments.v20.adc8_fault_diagnostic.stage import candidate,candidate_2500,candidate_2500_detail

ROOT=Path(__file__).resolve().parents[2]


def files(folder):
    return {p.name:p.read_bytes() for p in folder.iterdir() if p.is_file()}


class Adc8FaultDiagnosticTests(unittest.TestCase):
    def test_private_candidate_preserves_inputs_and_marks_fatal_only(self):
        sketch=files(ROOT/'arduino/v20/oscilloscope/sketch')
        relay=files(ROOT/'arduino/v20/relay')
        before=dict(sketch);out,paired=candidate(sketch,relay)
        self.assertEqual(sketch,before)
        self.assertIn(b'fail(1); return;',out['acquisition.h'])
        self.assertIn(b'fail(2); return;',out['acquisition.h'])
        self.assertIn(b'fail(3); return;',out['acquisition.h'])
        self.assertIn(b'fatal_errors ? acquisition::fatal_reason : acquisition::send_previous',out['sketch.ino'])
        self.assertEqual(out['native_profiles.h'],paired['native_profiles.h'])
        self.assertEqual(out['high_rate_profile.h'],paired['high_rate_profile.h'])

    def test_rejects_drift_and_reapplication(self):
        sketch=files(ROOT/'arduino/v20/oscilloscope/sketch')
        relay=files(ROOT/'arduino/v20/relay')
        damaged=dict(sketch);damaged['acquisition.h']+=b'\n'
        with self.assertRaises(ValueError):candidate(damaged,relay)
        out,paired=candidate(sketch,relay)
        with self.assertRaises(ValueError):candidate(out,paired)

    def test_fault_variant_is_paired_and_private_profile_is_scoped(self):
        import hashlib
        from unittest.mock import patch
        from tools import build_wav_current_v20 as firmware,build_rate22_relay_v20 as relay_tool
        from tools.trial_higher_rates_v20 import profiles
        from monitor.v20.receiver import unoq_native
        sketch=files(ROOT/'arduino/v20/oscilloscope/sketch')
        relay=files(ROOT/'arduino/v20/relay')
        receipt={'relay_sources':relay_tool.hashes(relay),'v20_sources':
                 {'sketch/'+n:hashlib.sha256(v).hexdigest() for n,v in sketch.items()}}
        with patch.object(firmware,'checked_local'):
            staged=firmware.candidate_sources(receipt,'test','higher-rates-fault')
        paired=relay_tool.prepare(sketch,relay,receipt,variant='higher-rates-fault')
        self.assertEqual(staged['native_profiles.h'],paired['native_profiles.h'])
        self.assertEqual(staged['high_rate_profile.h'],paired['high_rate_profile.h'])
        original=unoq_native.PROFILES
        with profiles('higher-rates-fault'):
            self.assertTrue(any(p['bits']==8 and p['ticks']==66 for p in unoq_native.PROFILES))
        self.assertIs(unoq_native.PROFILES,original)

    def test_2500_profile_only_in_private_pair(self):
        from tools.trial_higher_rates_v20 import profiles
        from monitor.v20.receiver import unoq_native
        from monitor.v20.receiver.unoq_acquisition import Configuration
        sketch=files(ROOT/'arduino/v20/oscilloscope/sketch')
        relay=files(ROOT/'arduino/v20/relay')
        out,paired=candidate_2500(sketch,relay)
        for name in ('native_profiles.h','high_rate_profile.h'):
            self.assertEqual(out[name],paired[name])
            self.assertNotIn(b'ticks==64',sketch[name])
        self.assertIn(b'{8, 1, 64, 3488}',out['native_profiles.h'])
        self.assertIn(b'(ticks==64 || ticks==66',out['high_rate_profile.h'])
        original=unoq_native.PROFILES
        with profiles('higher-rates-2500'):
            c=Configuration(8,2500000)
            self.assertEqual((c.period,c.node_pairs,c.channels),(64,3488,1))
        self.assertIs(unoq_native.PROFILES,original)

    def test_detailed_diagnostic_leaves_guards_and_pair_intact(self):
        sketch=files(ROOT/'arduino/v20/oscilloscope/sketch')
        relay=files(ROOT/'arduino/v20/relay')
        out,paired=candidate_2500_detail(sketch,relay)
        data=out['acquisition.h']
        for code in (b'fatal_reason=4',b'fatal_reason=5',b'fatal_reason=6',b'fatal_reason=7'):
            self.assertEqual(data.count(code),1)
        self.assertIn(b'fail(fatal_reason ? fatal_reason : 3)',data)
        self.assertEqual(out['high_rate_profile.h'],paired['high_rate_profile.h'])
        with self.assertRaises(ValueError):candidate_2500_detail(out,paired)


if __name__=='__main__':unittest.main()
