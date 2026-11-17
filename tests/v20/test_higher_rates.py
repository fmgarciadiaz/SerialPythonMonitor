import pathlib
import shutil
import subprocess
import tempfile
import unittest

from experiments.v20.higher_rates import profile

ROOT = pathlib.Path(__file__).resolve().parents[2] / 'arduino/v20'


def sources():
    names = ('native_profiles.h', 'high_rate_profile.h')
    sketch = {n: (ROOT / 'oscilloscope/sketch' / n).read_bytes() for n in (*names, 'sketch.ino')}
    relay = {n: (ROOT / 'relay' / n).read_bytes() for n in names}
    return sketch, relay


class HigherRatesTest(unittest.TestCase):
    def test_reversible_and_isolated(self):
        before = sources()
        staged = profile.candidate(*before)
        self.assertEqual(before, sources())
        for original, result in zip(before, staged):
            rows = b''.join(f'    {{{b}, 1, {t}, {p}}},\n'.encode() for b, t, p in profile.CANDIDATES)
            terms = b''.join(f'(bits=={b} && ticks=={t} && pairs=={p}) || '.encode() for b, t, p in profile.CANDIDATES)
            self.assertEqual(result['native_profiles.h'].replace(rows, b'', 1), original['native_profiles.h'])
            self.assertEqual(result['high_rate_profile.h'].replace(terms, b'', 1).replace(b'ticks==66 || ticks==67 || ', b'', 1), original['high_rate_profile.h'])
        self.assertEqual(staged[0]['sketch.ino'].replace(profile._NEW_COPY, profile._COPY, 1), before[0]['sketch.ino'])
        body = staged[0]['sketch.ino']
        self.assertLess(body.index(profile._NEW_COPY), body.index(b'read_frame=(read_frame+1U)%FRAME_SLOTS;', body.index(profile._NEW_COPY)))
        self.assertEqual(profile.profiles(*before)[1], staged[1])

    def test_reject_drift_and_reapplication(self):
        first, second = sources()
        with self.assertRaises(ValueError): profile.candidate(*profile.candidate(first, second))
        for name in ('native_profiles.h', 'high_rate_profile.h'):
            modified = dict(first, **{name: first[name] + b'\n'})
            with self.assertRaises(ValueError): profile.candidate(modified, second)
            with self.assertRaises(ValueError): profile.candidate(modified, dict(second, **{name: modified[name]}))
        with self.assertRaises(ValueError): profile.candidate(dict(first, **{'sketch.ino': first['sketch.ino'].replace(profile._COPY, b'unknown')}), second)

    def test_compiled_profiles(self):
        compiler = shutil.which('c++')
        if not compiler: self.skipTest('C++ compiler unavailable')
        sketch, _ = profile.candidate(*sources())
        checks = []
        for b, t, p in profile.CANDIDATES:
            checks.append(f'''{{ auto p=scope_native_find({b}, ({p}U<<16)|{t}U);
              if(!p || p->ticks!={t} || p->node_pairs!={p} || p->channels!=1) return 1;
              if(!scope_high_rate({b},1,{t},{p}) || scope_high_rate({b},2,{t},{p})) return 2;
              if(scope_queue_capacity({b},1,{t},{p})!={16 if b == 8 else 4}) return 3;
              if(scope_spi40({b},1,{t},{p})!={1 if b == 8 else 0}) return 4; }}''')
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory)
            for n in ('native_profiles.h', 'high_rate_profile.h'):
                (path / n).write_bytes(sketch[n])
            (path / 'additional_profiles.h').write_bytes((ROOT / 'oscilloscope/sketch/additional_profiles.h').read_bytes())
            (path / 'test.cpp').write_text('#include "native_profiles.h"\n#include "high_rate_profile.h"\nint main(){\n' + '\n'.join(checks) + '\nreturn 0;}')
            subprocess.run([compiler, '-std=c++17', str(path / 'test.cpp'), '-o', str(path / 'test')], check=True, capture_output=True)
            subprocess.run([str(path / 'test')], check=True)


if __name__ == '__main__': unittest.main()
