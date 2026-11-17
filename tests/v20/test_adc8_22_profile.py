import importlib.util
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE = ROOT / 'arduino/v20'
spec = importlib.util.spec_from_file_location('adc8_22_profile', ROOT / 'experiments/v20/adc8_22_profile/profile.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def sources():
    from tests.v20.rate22_fixture import baseline
    return tuple({k:v.decode() for k,v in baseline({name:(BASE/directory/name).read_bytes()
        for name in ('native_profiles.h','high_rate_profile.h','additional_profiles.h')}).items()}
        for directory in ('oscilloscope/sketch','relay'))


class ProfileStagingTest(unittest.TestCase):
    def test_pair_isolated_and_all_existing_text_preserved(self):
        for ticks in (72, 73):
            original = sources()
            staged = module.candidate(*original, ticks=ticks)
            for before, after in zip(original, staged):
                self.assertEqual(before['additional_profiles.h'], after['additional_profiles.h'])
                self.assertEqual(after['native_profiles.h'].replace(f'    {{8, 1, {ticks}, 3488}},\n', '', 1), before['native_profiles.h'])
                self.assertEqual(after['high_rate_profile.h'].replace(f'(bits==8 && ticks=={ticks} && pairs==3488) || ', '', 1).replace(f'ticks=={ticks} || ', '', 1), before['high_rate_profile.h'])
            self.assertEqual(original, sources())
            self.assertEqual(staged[0], staged[1])

    def test_reject_bad_ticks_reapplication_and_drift(self):
        first, second = sources()
        for ticks in (71, 74, True, '72'):
            with self.assertRaises(ValueError): module.candidate(first, second, ticks)
        staged = module.candidate(first, second)
        with self.assertRaises(ValueError): module.candidate(*staged)
        with self.assertRaises(ValueError): module.candidate(*staged, ticks=73)
        mismatch = dict(second, **{'native_profiles.h': second['native_profiles.h'] + '\n'})
        with self.assertRaises(ValueError): module.candidate(first, mismatch)
        drift = dict(first, **{'high_rate_profile.h': first['high_rate_profile.h'].replace(module._SPI_ANCHOR, '(drift', 1)})
        with self.assertRaises(ValueError): module.candidate(drift, drift)

    def test_compiled_profile_and_queue_contract(self):
        compiler = shutil.which('c++')
        if not compiler: self.skipTest('C++ compiler unavailable')
        for ticks in (72, 73):
            sketch, _ = module.candidate(*sources(), ticks=ticks)
            with tempfile.TemporaryDirectory() as directory:
                path = pathlib.Path(directory)
                for name, content in sketch.items(): (path / name).write_text(content)
                (path / 'test.cpp').write_text(f'''#include "native_profiles.h"
#include "high_rate_profile.h"
int main() {{
  auto p=scope_native_find(8, (3488U<<16)|{ticks}U);
  if(!p || p->ticks!={ticks} || p->node_pairs!=3488 || p->channels!=1) return 1;
  if(!scope_high_rate(8,1,{ticks},3488) || !scope_spi40(8,1,{ticks},3488)) return 2;
  if(scope_queue_capacity(8,1,{ticks},3488)!=16) return 3;
  if(scope_native_find(8, (3488U<<16)|71U)) return 4;
  return 0;
}}''')
                subprocess.run([compiler, '-std=c++17', str(path / 'test.cpp'), '-o', str(path / 'test')], check=True, capture_output=True)
                subprocess.run([str(path / 'test')], check=True)


if __name__ == '__main__': unittest.main()
