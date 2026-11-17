import json,unittest
from unittest.mock import patch
from tools import build_rate22_relay_v20 as builder
from monitor.v20.q_support.board import source_files
from monitor.v20.q_support.working_pair import RECEIPT
from experiments.v20.radio_spi42.stage import candidate,OLD,NEW

class PrivateClock(unittest.TestCase):
    def test_only_clock_and_profiles_change(self):
        root=builder.ROOT;folder=root/'arduino/v20/relay'
        relay={p.relative_to(folder).as_posix():p.read_bytes() for p in source_files(folder)}
        sketch={n:(root/'arduino/v20/oscilloscope/sketch'/n).read_bytes() for n in ('native_profiles.h','high_rate_profile.h')}
        receipt=json.loads(RECEIPT.read_text())
        base=builder.prepare(sketch,relay,receipt,variant='higher-rates')
        changed=builder.prepare(sketch,relay,receipt,variant='higher-rates-spi42')
        self.assertEqual({n for n in base if base[n]!=changed[n]},{'unoq_config_stream.c'})
        self.assertEqual(changed['unoq_config_stream.c'].replace(NEW,OLD),base['unoq_config_stream.c'])
        with self.assertRaises(ValueError):candidate(changed)
    def test_firmware_mapping_stays_explicit(self):
        with patch.object(builder,'validate_build',return_value={'variant':'higher-rates'}):
            self.assertEqual(builder.validate_firmware(None,'fake','higher-rates-spi42')['variant'],'higher-rates')
        with patch.object(builder,'validate_build',return_value={'variant':'higher-rates15'}):
            with self.assertRaises(ValueError):builder.validate_firmware(None,'fake','higher-rates-spi42')
