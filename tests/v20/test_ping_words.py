import unittest
from pathlib import Path
from experiments.v20.ping_words.stage import candidate, original_protocol


class PingStageTests(unittest.TestCase):
    def sources(self):
        root=Path(__file__).resolve().parents[2]/'arduino/v20/oscilloscope/sketch'
        files={p.name:p.read_bytes() for p in root.iterdir() if p.is_file()}
        files.pop('ping_words.h',None)
        files['benchmark_protocol.h']=original_protocol(files['benchmark_protocol.h'])
        return files

    def test_only_pattern_loop_and_helper_change(self):
        files=self.sources();changed=candidate(files)
        self.assertEqual({k for k in changed if changed[k]!=files.get(k)},
                         {'benchmark_protocol.h','ping_words.h'})
        original=files['benchmark_protocol.h'].split(b'SCOPE_FAST_HOT inline bool valid_ping')[1].split(b'    const uint32_t seed')[0]
        staged=changed['benchmark_protocol.h'].split(b'SCOPE_FAST_HOT inline bool valid_ping')[1].split(b'    const uint32_t seed')[0]
        self.assertEqual(staged,original) # Header/CRC rejection remains exact.

    def test_unknown_or_repeated_patch_is_rejected(self):
        files=self.sources()
        with self.assertRaises(ValueError):candidate(candidate(files))
        files['benchmark_protocol.h']=files['benchmark_protocol.h'].replace(b'if(actual!=(seed^masks[i]))',b'if(actual==0)')
        with self.assertRaises(ValueError):candidate(files)
