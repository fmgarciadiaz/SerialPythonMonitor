"""Private paired RF screening; public profiles and installed pair stay unchanged."""
import argparse,json,sys
from contextlib import contextmanager
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from experiments.v20.higher_rates.profile import CANDIDATES
from tools.trial_rate22_v20 import paired_build
from tools.paired_rate22_backend_v20 import Rate22Backend
from tools.trial_wav_current_v20 import trial

def candidate_rows(variant):
    if variant in ('higher-rates-2500','higher-rates-2500-detail'):return ((8,64,3488),)+CANDIDATES
    if variant in ('higher-rates','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-fault'):return CANDIDATES
    if variant=='higher-rates15':
        from experiments.v20.higher_rates15.profile import CANDIDATES as rows
        return rows
    raise ValueError('Unknown private rate variant')

@contextmanager
def profiles(variant='higher-rates'):
    from monitor.v20.receiver import unoq_native as native
    original=native.PROFILES
    additions=tuple(dict(bits=b,channels=1,ticks=t,node_pairs=n,queue_slots=16 if b==8 else 4,
        internal_only=True,headroom=False,optimized_transport=True,validation='private higher-rate RF screen') for b,t,n in candidate_rows(variant))
    if any((p['bits'],p['ticks'])==(q['bits'],q['ticks']) for p in original for q in additions):
        raise ValueError('Candidate already in catalog')
    native.PROFILES=original+additions
    try:yield
    finally:native.PROFILES=original

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--serial',required=True);p.add_argument('--build-report',type=Path,required=True)
    p.add_argument('--relay-report',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--bits',type=int,choices=(8,10,12,14),required=True)
    p.add_argument('--ticks',type=int,required=True);p.add_argument('--seconds',type=int,choices=(10,20,60,120),default=20)
    p.add_argument('--extra-case',action='append',default=[],metavar='BITS:TICKS')
    p.add_argument('--radio',action='store_true',help='After RF screen, test RADIO to A0 at 40 kHz')
    p.add_argument('--hold-seconds',type=int,choices=(20,120),default=20)
    a=p.parse_args()
    if a.radio and (a.extra_case or a.seconds!=20):p.error('RADIO requires one 20-second RF screen')
    build=paired_build(a.build_report,a.relay_report,a.serial)
    rows=candidate_rows(build['variant'])
    try: cases=[(a.bits,a.ticks)]+[tuple(map(int,v.split(':'))) for v in a.extra_case]
    except ValueError:p.error('Cases must be BITS:TICKS')
    if any(len(c)!=2 or not any((b,t)==c for b,t,n in rows) for c in cases):p.error('Unknown staged candidate')

    from monitor.v20.process_activity import MacActivity,acquisition_activity_mode
    mode=acquisition_activity_mode('receiver')
    activity=MacActivity(mode) if mode!='off' else None
    try:
        with profiles(build['variant']):
            result=trial(a.serial,a.build_report,a.output,backend=Rate22Backend(a.serial,a.relay_report),
                validate=lambda path,serial:paired_build(path,a.relay_report,serial),
                rf_cases=tuple((b,160000000//t,a.seconds) for b,t in cases),
                radio_after_rf=a.radio,radio_hold_seconds=a.hold_seconds,
                radio_target=(a.bits,160000000//a.ticks) if a.radio else None)
    finally:
        if activity is not None:activity.close()
    print(json.dumps({k:result.get(k) for k in ('ok','restored','pending','error')}))
    return 0 if result['ok'] else 1
if __name__=='__main__':raise SystemExit(main())
