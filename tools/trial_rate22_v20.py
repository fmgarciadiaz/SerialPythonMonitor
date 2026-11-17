"""Source-bound private ADC8/72 pair trial. Restores installed V20 after tests."""
import argparse
import json
from pathlib import Path
import signal
import sys
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from tools.trial_wav_current_v20 import trial,validate_build
from tools.paired_rate22_backend_v20 import Rate22Backend,validate_relay
from tools.rate22_context_v20 import profile_context


def paired_build(firmware_path,relay_path,serial):
    build=validate_build(firmware_path,serial)
    relay_path=str(Path(relay_path).resolve())
    return dict(build,paired_relay_report=relay_path,paired_relay=validate_relay(relay_path,build,serial))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--serial',required=True);p.add_argument('--build-report',type=Path,required=True)
    p.add_argument('--relay-report',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--hold-seconds',type=int,choices=(20,120),default=20);args=p.parse_args()
    paired_build(args.build_report,args.relay_report,args.serial) # Before any lease/hardware.
    def cancel(*_):raise KeyboardInterrupt('Cancelled; durable same-pair rollback remains owned')
    for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,cancel)
    with profile_context():
        result=trial(args.serial,args.build_report,args.output,backend=Rate22Backend(args.serial,args.relay_report),
            validate=lambda path,serial:paired_build(path,args.relay_report,serial),radio_after_rf=True,radio_hold_seconds=args.hold_seconds)
    print(json.dumps(dict(ok=result['ok'],restored=result.get('restored'),pending=result.get('pending'),error=result.get('error'))))
    return 0 if result['ok'] else 1
if __name__=='__main__':raise SystemExit(main())
