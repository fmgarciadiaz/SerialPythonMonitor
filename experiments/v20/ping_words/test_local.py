"""Generate exact protocol variants in temporary storage, then compare with ASan."""
from pathlib import Path
import subprocess
import tempfile
from experiments.v20.ping_words.stage import candidate, original_protocol
ROOT=Path(__file__).resolve().parents[3]

def run():
    source=ROOT/'arduino/v20/oscilloscope/sketch'
    baseline=original_protocol((source/'benchmark_protocol.h').read_bytes())
    staged=candidate({'benchmark_protocol.h':baseline})
    with tempfile.TemporaryDirectory(prefix='arduscopio-ping-') as tmp:
        folder=Path(tmp)
        (folder/'baseline_protocol.h').write_bytes(baseline)
        (folder/'candidate_protocol.h').write_bytes(staged['benchmark_protocol.h'])
        (folder/'ping_words.h').write_bytes(staged['ping_words.h'])
        command=['clang++','-std=c++17','-O2','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I'+str(folder),'-I'+str(source),str(Path(__file__).with_name('test_protocol.cpp')),'-o',str(folder/'test')]
        subprocess.run(command,check=True)
        return subprocess.check_output([str(folder/'test')],text=True).strip()
if __name__=='__main__':print(run())
