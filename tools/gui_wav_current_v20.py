"""Private child connection bound to one active, parent-owned relay trial."""
from contextlib import contextmanager,nullcontext
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
ENV = 'ARDUSCOPIO_WAV_TRIAL_BINDING'
SHA_ENV = ENV + '_SHA256'
HOST_FILES=('monitor/v20/temporal_raster.py','monitor/v20/receiver/native_unpack.py',
            'monitor/v20/io/receiver_process.py','monitor/v20/radio_am.py',
            'monitor/v20/radio_stream.py','monitor/v20/radio_output.py',
            'tools/gui_live_smoke_v20.py','tools/gui_wav_current_v20.py')
HIGHER_VARIANTS = ('higher-rates', 'higher-rates15','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-fault','higher-rates-2500','higher-rates-2500-detail')
PAIRED_VARIANTS = ('rate-22', *HIGHER_VARIANTS)


def candidate(binding):
    from tools.trial_higher_rates_v20 import candidate_rows
    bits,rate=binding.get('target_bits'),binding.get('target_rate')
    matches=[(b,t,n) for b,t,n in candidate_rows(binding['build']['variant'])
             if type(bits) is int and type(rate) is int and (b,160000000//t)==(bits,rate)]
    if len(matches)!=1:raise ValueError('Invalid private GUI target')
    return matches[0]


def binding_context(binding):
    variant=binding['build'].get('variant')
    if variant=='rate-22':
        from tools.rate22_context_v20 import profile_context
        return profile_context()
    if variant in HIGHER_VARIANTS:
        from tools.trial_higher_rates_v20 import profiles
        return profiles(variant)
    return nullcontext()


def candidate_audio_context(binding):
    from monitor.v20 import radio_output,radio_output_panel
    bits,ticks,pairs=candidate(binding);rate=binding['target_rate']
    modules=(radio_output,radio_output_panel)
    originals=[(m,m.acquisition_error) for m in modules]
    def guard(config):
        native=getattr(config,'_native',None) or {}
        if (getattr(config,'bits',None),getattr(config,'rate',None),native.get('ticks'),
                native.get('node_pairs'),native.get('channels'))==(bits,rate,ticks,pairs,1):return None
        return originals[0][1](config)
    for module,_ in originals:module.acquisition_error=guard
    poll=radio_output_panel.radio_poll_interval
    source_class=radio_output_panel.RadioDacSource
    if ((bits,ticks,pairs)==(8,66,3488) and
            binding.get('build',{}).get('paired_relay',{}).get('variant')=='higher-rates-fault-accept'):
        class PacedRadioDacSource(source_class):
            chunk_burst=2
        radio_output_panel.RadioDacSource=PacedRadioDacSource
    if (bits,ticks)==(8,67):
        def interval(source,config,input_rate,input_source):
            native=getattr(config,'_native',None) or {}
            if ((getattr(config,'bits',None),getattr(config,'rate',None),native.get('ticks'),
                 native.get('node_pairs'),native.get('channels'))==(bits,rate,ticks,pairs,1)
                    and input_rate==40000 and input_source=='RADIO' and source.rate==40000):return .04
            return poll(source,config,input_rate,input_source)
        radio_output_panel.radio_poll_interval=interval
    def restore():
        for module,original in originals:module.acquisition_error=original
        radio_output_panel.radio_poll_interval=poll
        radio_output_panel.RadioDacSource=source_class
    return restore


def load_binding(serial):
    from tools.trial_wav_current_v20 import digest, validate_build, pending_path
    path=Path(os.environ[ENV]).resolve()
    if not path.is_relative_to(ROOT/'diagnosticos/resultados_v20'):
        raise ValueError('Trial diagnostic binding required')
    if digest(path)!=os.environ[SHA_ENV]:raise ValueError('Trial binding changed')
    binding=json.loads(path.read_text())
    if 'host_sources' in binding:
        expected={name:digest(ROOT/name) for name in HOST_FILES}
        if binding['host_sources']!=expected:raise ValueError('Host sources changed during trial')
    if (binding.get('version')!=20 or binding.get('private') is not True or
            binding.get('promoted') is not False or binding.get('serial')!=serial):
        raise ValueError('Invalid private trial binding')
    os.kill(binding['owner_pid'],0)
    pending=json.loads(pending_path(serial).read_text())
    if (pending.get('token')!=binding['token'] or pending.get('identity')!=binding['baseline']['identity']
            or pending.get('action')!='private_tcp_trial'):
        raise ValueError('Trial no longer owns pending recovery')
    build=validate_build(binding['build_path'],serial)
    if build.get('variant') in PAIRED_VARIANTS:
        from tools.paired_rate22_backend_v20 import validate_relay
        path=binding['build']['paired_relay_report']
        build=dict(build,paired_relay_report=path,paired_relay=validate_relay(path,build,serial))
    if build!=binding['build']:raise ValueError('Trial build changed')
    if build.get('variant') in HIGHER_VARIANTS:candidate(binding)
    # This child deliberately shares the parent's lease, never acquires a new one.
    key=hashlib.sha256(str(serial).encode()).hexdigest()[:20]
    lock_path=Path(tempfile.gettempdir())/f'serialmonitor-q-{os.getuid()}-{key}.lock'
    with lock_path.open('r+') as lock:
        try:fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:pass
        else:
            fcntl.flock(lock.fileno(),fcntl.LOCK_UN)
            raise ValueError('Trial parent no longer owns board')
        lock.seek(0)
        if not lock.read().startswith(f"PID {binding['owner_pid']} · "):
            raise ValueError('Board owner differs from trial parent')
    return binding


@contextmanager
def _connection(serial,binding):
    from tools.trial_wav_current_v20 import WavTrialBackend as TrialBackend
    from tools.relay_wire_metrics_v19 import observe_connection,set_metrics_profile
    from monitor.v20.receiver.unoq_acquisition import Configuration
    from monitor.v20.receiver.unoq_config_receiver import OutputReceiver
    if binding['build'].get('variant') in PAIRED_VARIANTS:
        from tools.paired_rate22_backend_v20 import Rate22Backend
        backend=Rate22Backend(serial,binding['build']['paired_relay_report'])
    else:backend=TrialBackend(serial)
    profiling=binding['build'].get('variant') in ('chunk-profile','prepare-profile')
    if profiling:
        from experiments.v20.wav_chunk_profile.collector import Stream
        if binding['build'].get('variant')=='prepare-profile':
            from experiments.v20.prepare_profile.stage import NAMES
            profiler=Stream(NAMES)
        else:profiler=Stream()
    def verify():
        load_binding(serial)
        return backend.private_identity(binding['baseline'],binding['build'],binding['token'],binding['candidate_id'])
    identity=verify();backend.normal_rejection()
    variant=binding['build'].get('variant')
    bits,rate=((binding['target_bits'],binding['target_rate']) if variant in HIGHER_VARIANTS else
               (8,2222222 if variant=='rate-22' else 2000000))
    set_metrics_profile(bits,rate,configuration=Configuration)
    with backend.receiver() as receiver:
        connected=receiver.connection;connected.identity=identity
        original=connected.read
        def read():
            os.kill(binding['owner_pid'],0)
            data=original()
            if profiling:profiler.feed(data)
            return data
        connected.read=read
        try:
            if profiling:
                yield connected
            else:
                with observe_connection(connected,Path(os.environ[ENV]).parent/'wire_metrics.json',
                        receiver_class=OutputReceiver,configuration=Configuration):
                    yield connected
        finally:
            connected.read=original
            if profiling:
                from monitor.v20.q_support.prepare import atomic_report
                directory=Path(os.environ[ENV]).parent
                atomic_report(directory/'profile.json',profiler.report())
                atomic_report(directory/'wire_metrics.json',dict(performance_acceptance_eligible=False,
                    native_counters_expected=False,frames=profiler.frames,samples=profiler.samples,
                    note='Private tagged profiling metadata: standard margin observer disabled; full receiver and profiler retain integrity checks.'))
    verify()


@contextmanager
def connection(serial):
    binding=load_binding(serial)
    with binding_context(binding):
        with _connection(serial,binding) as connected:yield connected


def main():
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--trial-binding',required=True,type=Path)
    args,remaining=parser.parse_known_args()
    os.environ[ENV]=str(args.trial_binding.resolve())
    # Parent supplied immutable SHA, never accept a replacement computed here.
    binding=load_binding(json.loads(args.trial_binding.read_text())['serial'])
    variant=binding['build'].get('variant')
    private22=variant=='rate-22'
    if variant in HIGHER_VARIANTS:
        target_parser=argparse.ArgumentParser(add_help=False)
        target_parser.add_argument('--bits',type=int,default=8);target_parser.add_argument('--rate',type=int,default=1600000)
        target,_=target_parser.parse_known_args(remaining)
        if (target.bits,target.rate)!=(binding['target_bits'],binding['target_rate']):
            raise ValueError('GUI target differs from trial binding')
    from tools.rate22_context_v20 import profile_context,audio_context,RATE
    context=binding_context(binding);context.__enter__()
    from monitor.v20.io import receiver_process
    from monitor.v20 import app as app_module
    from tools.gui_private_v20 import enable_internal_2m,enable_internal_audio_2m
    original=receiver_process.ReceiverProcess
    from tools.gui_wav_current_v20 import connection as child_connection
    class TrialReceiver(original):
        def __init__(self,*values,**options):
            options.update(connection_factory=child_connection,capture_lifecycle=True,recovery_seconds=10,
                snapshot_dir=str(args.trial_binding.resolve().parent/'gui_sessions'))
            super().__init__(*values,**options)
    receiver_process.ReceiverProcess=TrialReceiver
    if private22:
        from tools.gui_private_v20 import expose_private_rate
        restore_rate=expose_private_rate(app_module,8,RATE)
        restore_audio=audio_context()
    elif variant in HIGHER_VARIANTS:
        from tools.gui_private_v20 import expose_private_rate
        restore_rate=expose_private_rate(app_module,binding['target_bits'],binding['target_rate'])
        restore_audio=candidate_audio_context(binding)
    else:
        restore_rate=enable_internal_2m(app_module,8,2000000)
        restore_audio=enable_internal_audio_2m()
    try:
        sys.argv=[str(ROOT/'tools/gui_live_smoke_v20.py'),*remaining]
        from tools.gui_live_smoke_v20 import main as smoke
        return smoke()
    finally:
        restore_audio();restore_rate();receiver_process.ReceiverProcess=original;context.__exit__(None,None,None)


if __name__=='__main__':raise SystemExit(main())
