"""Private host-only RADIO polling trial on the unchanged installed V20 pair."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
ENV='ARDUSCOPIO_RADIO_POLL_OUTPUT'
RATE_ENV='ARDUSCOPIO_RADIO_POLL_RATE'


def scene_assertions(report):
    stages=report.get('stages',[])
    periodic=[s for s in stages if s.get('stage')=='periodic']
    audio=[s for s in periodic if s.get('radio_playing_seconds') is not None]
    return dict(
        gpu_visible_with_frames=any(s.get('gpu_scene_visible') and s.get('gpu_scene_frames',0)>0 for s in stages),
        periodic_exposure=bool(periodic) and all(s.get('exposed') for s in periodic),
        gpu_progress=len(periodic)>1 and periodic[-1].get('gpu_scene_frames',0)>periodic[0].get('gpu_scene_frames',0),
        gpu_during_audio=len(audio)>1 and all(s.get('gpu_scene_visible') for s in audio)
            and all(b.get('gpu_scene_frames',0)>a.get('gpu_scene_frames',0) for a,b in zip(audio,audio[1:])))


@contextmanager
def connection(serial):
    from monitor.v20.io.live_connection import installed_connection
    from monitor.v20.receiver.unoq_acquisition import Configuration
    from monitor.v20.receiver.unoq_config_receiver import OutputReceiver
    from tools.relay_wire_metrics_v19 import observe_connection,set_metrics_profile
    set_metrics_profile(8,int(os.environ.get(RATE_ENV,'2000000')),configuration=Configuration)
    with installed_connection(serial) as connected:
        with observe_connection(connected,Path(os.environ[ENV])/'wire_metrics.json',
                receiver_class=OutputReceiver,configuration=Configuration):
            yield connected


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--serial',required=True)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--poll-ms',required=True,type=int,choices=(40,80))
    parser.add_argument('--hold-seconds',type=int,choices=(20,120),default=20)
    parser.add_argument('--rate',type=int,choices=(2000000,2222222),default=2000000)
    parser.add_argument('--gpu-scene',action='store_true',help='Private GPU scene trial; product defaults unchanged')
    parser.add_argument('--trace-stalls',action='store_true',help='Capture bounded diagnostic stacks during GUI stalls')
    parser.add_argument('--profile-render',action='store_true',help='Profile one in ten render callbacks')
    parser.add_argument('--legacy-gpu-cadence',action='store_true',help='Private A/B: keep the previous renderer pacing')
    parser.add_argument('--gpu-frame-budget',action='store_true',help='Private A/B: reserve half the GUI time between GPU frames')
    args=parser.parse_args()
    if args.legacy_gpu_cadence and not args.gpu_scene:parser.error('Legacy GPU cadence requires --gpu-scene')
    if args.gpu_frame_budget and (not args.gpu_scene or args.legacy_gpu_cadence):parser.error('Frame budget requires GPU without legacy override')
    output=args.output.resolve()
    if not output.is_relative_to(ROOT/'diagnosticos/resultados_v20'):
        parser.error('Use a new V20 diagnostics directory')
    output.mkdir(exist_ok=False,parents=True)
    from monitor.v20.q_support.prepare import atomic_report
    atomic_report(output/'probe.json',dict(private=True,promoted=False,serial=args.serial,
        poll_ms=args.poll_ms,adc_bits=8,adc_rate=args.rate,a0_rate=40000,
        frequency_khz=710,hold_seconds=args.hold_seconds,changes_firmware=False,changes_relay=False,
        gpu_scene=args.gpu_scene,legacy_gpu_cadence=args.legacy_gpu_cadence,
        gpu_frame_budget=args.gpu_frame_budget,
        profile_render=args.profile_render,trace_stalls=args.trace_stalls))
    os.environ[ENV]=str(output)
    os.environ[RATE_ENV]=str(args.rate)
    from monitor.v20.io import receiver_process
    from monitor.v20 import app as app_module
    restore_gpu=lambda:None
    restore_cadence=lambda:None
    if args.gpu_scene:
        from experiments.v20.gpu_scene.install import install
        restore_gpu=install(app_module)
        from monitor.v20.gpu_scene import SceneRaster
        previous_budget=SceneRaster.use_frame_budget
        previous_cadence=SceneRaster.frame_interval
        SceneRaster.use_frame_budget=args.gpu_frame_budget
        if args.legacy_gpu_cadence:
            SceneRaster.frame_interval=lambda *_:None
        def restore_cadence():
            SceneRaster.frame_interval=previous_cadence;SceneRaster.use_frame_budget=previous_budget
    from monitor.v20.radio_output import RadioDacSource
    from monitor.v20 import radio_output_panel
    from tools.gui_private_v20 import enable_internal_2m,enable_internal_audio_2m
    from tools.probe_radio_poll_v20 import connection as child_connection
    original=receiver_process.ReceiverProcess
    class PollReceiver(original):
        def __init__(self,*values,**options):
            options.update(connection_factory=child_connection,capture_lifecycle=True,
                recovery_seconds=10,snapshot_dir=str(output/'sessions'))
            super().__init__(*values,**options)
    receiver_process.ReceiverProcess=PollReceiver
    old_poll=RadioDacSource.poll_interval
    old_policy=radio_output_panel.radio_poll_interval
    radio_output_panel.radio_poll_interval=lambda *_: args.poll_ms/1000
    RadioDacSource.poll_interval=args.poll_ms/1000
    # The accepted 72-tick profile needs no private catalogue or audio bypass.
    restore_rate=enable_internal_2m(app_module,8,args.rate) if args.rate==2000000 else lambda:None
    restore_audio=enable_internal_audio_2m() if args.rate==2000000 else lambda:None
    try:
        sys.argv=[str(ROOT/'tools/gui_live_smoke_v20.py'),'--serial',args.serial,
            '--output',str(output/'gui.json'),'--bits','8','--rate',str(args.rate),
            '--frequency-khz','710','--duration',str(args.hold_seconds+20),
            '--hold-radio-seconds',str(args.hold_seconds),'--no-retune']
        if args.gpu_scene:
            sys.argv+=['--radio-time-view','--window-seconds','1','--detail-percent','100','--keep-visible']
        if args.trace_stalls:sys.argv+=['--stall-trace']
        if args.profile_render:sys.argv+=['--profile-render']
        from tools.gui_live_smoke_v20 import main as smoke
        code=smoke()
        if args.gpu_scene:
            import json
            report=json.loads((output/'gui.json').read_text())
            checks=scene_assertions(report)
            atomic_report(output/'gpu_assertions.json',dict(checks,gui_exit_code=code))
            if not all(checks.values()):return 1
        return code
    finally:
        restore_audio();restore_rate()
        RadioDacSource.poll_interval=old_poll
        radio_output_panel.radio_poll_interval=old_policy
        receiver_process.ReceiverProcess=original
        restore_gpu()
        restore_cadence()


if __name__=='__main__':raise SystemExit(main())
