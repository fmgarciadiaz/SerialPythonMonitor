"""Compile the isolated candidate, without changing the installed V21 sources."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.board import Board, source_files
from monitor.v21.q_support.recovery import RecoveryBackend
from experiments.v21.node_prefetch.dual_stage import candidate as dual_candidate, fault_candidate as dual_fault_candidate
from experiments.v21.node_prefetch.stage import candidate, deferred_candidate, scratch_only_candidate
from experiments.v21.node_prefetch.rate2424_stage import candidate as rate_candidate
from experiments.v21.node_prefetch.high_bits_stage import candidate as high_bits_candidate
from experiments.v21.node_prefetch.new_high_stage import candidate as new_high_candidate
from experiments.v21.node_prefetch.queue16_high_stage import candidate as queue16_candidate
from experiments.v21.node_prefetch.queue16_high_stage import faster_candidate
from experiments.v21.node_prefetch.extreme8_stage import candidate as extreme8_candidate
from experiments.v21.node_prefetch.extreme8_stage import acquisition_diagnostic, diagnostic as extreme8_diagnostic
from experiments.v21.node_prefetch.extreme8_stage import priority_diagnostic as extreme8_priority
from experiments.v21.node_prefetch.extreme8_stage import priority_candidate as extreme8_priority_clean


def precompute_a0_ramp(sketch):
    """Keep the Q15 curve and DMA behavior while reducing work at Stop."""
    source = sketch['generator_dma.h']
    anchor = b'    for(unsigned i=0;i<slew_steps-1;++i) {'
    first = source.index(anchor)
    last = source.index(b'        slew_samples[i]=', first)
    table = b"""    static constexpr auto weights = [] {
        struct Table { uint16_t values[slew_steps-1]; };
        Table table{};
        for (unsigned i=0;i<slew_steps-1;++i) {
            const int32_t x=int32_t((i+1)*32768U/(slew_steps-1));
            const int32_t square=(x*x)>>15;
            table.values[i]=(square*(98304-2*x))>>15;
        }
        return table;
    }();
    for(unsigned i=0;i<slew_steps-1;++i) {
        const int32_t weight=weights.values[i];
"""
    sketch['generator_dma.h'] = source[:first] + table + source[last:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    variants = parser.add_mutually_exclusive_group()
    variants.add_argument('--dual-rates', action='store_true')
    parser.add_argument('--dual-fault', action='store_true',
                        help='Record the MCU fatal stage in a private dual build.')
    variants.add_argument('--deferred-scratch', action='store_true')
    variants.add_argument('--scratch-only', action='store_true')
    variants.add_argument('--rate2424', action='store_true')
    variants.add_argument('--high-bits', action='store_true')
    variants.add_argument('--new-high', action='store_true')
    variants.add_argument('--queue16-high', action='store_true')
    variants.add_argument('--faster-10-12', action='store_true')
    variants.add_argument('--extreme8', action='store_true')
    variants.add_argument('--extreme8-diagnostic', action='store_true')
    variants.add_argument('--acquisition-diagnostic', action='store_true')
    variants.add_argument('--adc8-fast-poll', action='store_true',
                          help='Private DMA polling at 500 µs for the installed ADC8/2.50 MS/s profile only.')
    parser.add_argument('--adc8-poll-750', action='store_true',
                        help='Use 750 µs DMA polling on the diagnostic ADC8/2.50 MS/s profile.')
    parser.add_argument('--precompute-a0-ramp', action='store_true',
                        help='Precompute the existing A0 ramp weights in a diagnostic build.')
    parser.add_argument('--bypass-a0-ramp', action='store_true',
                        help='Private A/B only: bypass PCM start/stop ramp.')
    variants.add_argument('--extreme8-priority', action='store_true')
    variants.add_argument('--extreme8-priority-clean', action='store_true')
    args = parser.parse_args()
    if args.dual_fault and not args.dual_rates:
        parser.error('--dual-fault requires --dual-rates')
    if args.adc8_poll_750 and not args.acquisition_diagnostic:
        parser.error('--adc8-poll-750 requires --acquisition-diagnostic')
    if args.precompute_a0_ramp and (not args.acquisition_diagnostic or args.bypass_a0_ramp):
        parser.error('--precompute-a0-ramp requires the diagnostic build with the ramp enabled')
    if args.bypass_a0_ramp and not args.acquisition_diagnostic:
        parser.error('--bypass-a0-ramp requires --acquisition-diagnostic')
    if args.output.exists():
        raise FileExistsError(args.output)
    board = Board(json.loads(Path('arduino/v21/unoq.json').read_text()))
    original = {p.name: p.read_bytes() for p in (board.local / 'sketch').iterdir() if p.is_file()}
    transform = scratch_only_candidate if args.scratch_only else deferred_candidate if args.deferred_scratch else candidate
    relay_root = Path('arduino/v21/relay')
    relay = {p.name: p.read_bytes() for p in relay_root.iterdir() if p.is_file()}
    if args.dual_rates:
        transform = dual_fault_candidate if args.dual_fault else dual_candidate
        changed, changed_relay = transform(original, relay)
    elif args.adc8_fast_poll:
        changed, changed_relay = dict(original), relay
    else:
        changed, changed_relay = acquisition_diagnostic(original,relay) if args.acquisition_diagnostic else extreme8_priority_clean(original,relay) if args.extreme8_priority_clean else extreme8_priority(original,relay) if args.extreme8_priority else extreme8_diagnostic(original,relay) if args.extreme8_diagnostic else extreme8_candidate(original,relay) if args.extreme8 else faster_candidate(original,relay) if args.faster_10_12 else queue16_candidate(original,relay) if args.queue16_high else new_high_candidate(original,relay) if args.new_high else rate_candidate(original, relay) if args.rate2424 else (high_bits_candidate(original) if args.high_bits else transform(original), relay)
    if args.adc8_fast_poll or args.adc8_poll_750:
        poll_us = 750 if args.adc8_poll_750 else 500
        source = changed['acquisition.h']
        old = b'        k_sleep(K_MSEC(DMA_POLL_MS));'
        new = ('        if (bits==8 && period==64U && single() && node_pairs()==3488U) '
               f'k_sleep(K_USEC({poll_us}));\n        else k_sleep(K_MSEC(DMA_POLL_MS));'.encode())
        if source.count(old) != 1:
            raise RuntimeError('DMA poll call changed')
        changed['acquisition.h'] = source.replace(old, new, 1)
    if args.precompute_a0_ramp:
        precompute_a0_ramp(changed)
    if args.bypass_a0_ramp:
        for name, level in (('wav.h', b'0'), ('wav_dma.h', b'2048')):
            call = b'generator_hw::stop_smooth(' + level + b')'
            if changed[name].count(call) != 1:
                raise RuntimeError('A0 ramp call changed: ' + name)
            changed[name] = changed[name].replace(call, b'generator_hw::stop(' + level + b')')
    build_relay = (args.dual_rates or args.rate2424 or args.new_high or args.queue16_high
                   or args.faster_10_12 or args.extreme8 or args.extreme8_diagnostic
                   or args.extreme8_priority or args.extreme8_priority_clean)
    with tempfile.TemporaryDirectory(prefix='v21-prefetch-') as temporary:
        stage = Path(temporary) / 'app'
        for path in source_files(board.local):
            target = stage / path.relative_to(board.local)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        for name, content in changed.items():
            (stage / 'sketch' / name).write_bytes(content)
        with board_owner(board.serial, 'Compile private node-prefetch candidate'):
            backend = RecoveryBackend(board.serial)
            identity = backend.preflight()['identity']
            board.local = stage
            board.compile(args.output)
            if build_relay:
                remote = board.shell('mktemp', '-d', '/tmp/v21-relay-build.XXXXXXXX', capture=True).stdout.strip()
                try:
                    with tempfile.TemporaryDirectory() as relay_tmp:
                        for name, data in changed_relay.items():
                            p = Path(relay_tmp) / name
                            p.write_bytes(data)
                            board.run('push', str(p), remote + '/' + name, capture=True)
                    uid = board.shell('id','-u',capture=True).stdout.strip()
                    gid = board.shell('id','-g',capture=True).stdout.strip()
                    board.shell('docker','run','--rm','--network','none','--user',uid+':'+gid,
                                '-v',remote+':/build','q-gcc','cc','-O2','-std=c11','-Wall','-Wextra',
                                '/build/unoq_config_stream.c','-lm','-o','/build/relay.bin')
                    board.run('pull',remote+'/relay.bin',str(args.output/'relay.bin'),capture=True)
                finally:
                    board.shell('rm','-rf',remote)
            if backend.preflight()['identity'] != identity:
                raise RuntimeError('Installed identity changed during compilation')
        # Keep the exact changed sources alongside their binary; trial checks them.
        sources = args.output / 'candidate_sources'
        sources.mkdir()
        for name, content in changed.items():
            if original.get(name) != content or (args.faster_10_12 and name == 'native_profiles.h'):
                (sources / name).write_bytes(content)
        if args.dual_rates or args.new_high or args.queue16_high or args.faster_10_12 or args.extreme8 or args.extreme8_diagnostic or args.extreme8_priority or args.extreme8_priority_clean:
            (args.output/'relay_native_profiles.h').write_bytes(changed_relay['native_profiles.h'])
        binary = args.output / 'sketch.ino.bin'
        metadata = dict(baseline=identity, dual_rates=args.dual_rates,
                        adc8_fast_poll=args.adc8_fast_poll,
                        adc8_poll_750=args.adc8_poll_750,
                        acquisition_diagnostic=args.acquisition_diagnostic or args.dual_fault,
                        bypass_a0_ramp=args.bypass_a0_ramp,
                        precompute_a0_ramp=args.precompute_a0_ramp,
                        deferred_scratch=args.deferred_scratch,
                        scratch_only=args.scratch_only,
                        rate2424=args.rate2424,
                        high_bits=args.high_bits,
                        new_high=args.new_high or args.queue16_high or args.faster_10_12 or args.extreme8 or args.extreme8_diagnostic or args.extreme8_priority or args.extreme8_priority_clean,
                        extreme8=args.extreme8 or args.extreme8_diagnostic or args.extreme8_priority or args.extreme8_priority_clean,
                        extreme8_diagnostic=args.extreme8_diagnostic or args.extreme8_priority,
                        queue16_high=args.queue16_high or args.faster_10_12,
                        relay_sha256=hashlib.sha256((args.output/'relay.bin').read_bytes()).hexdigest() if build_relay else identity['relay_sha256'],
                        firmware_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                        performance_acceptance_eligible=args.adc8_fast_poll or args.scratch_only or args.rate2424 or args.high_bits or args.new_high or args.queue16_high or args.faster_10_12 or args.extreme8 or args.extreme8_priority_clean,
                        counter_semantics='dual screening only' if args.dual_rates else 'installed timing, ADC8 DMA poll changed' if args.adc8_fast_poll else 'fatal reason on error, timing otherwise' if args.acquisition_diagnostic or args.extreme8_diagnostic or args.extreme8_priority else 'legacy take-to-release' if args.scratch_only or args.rate2424 or args.high_bits or args.new_high or args.queue16_high or args.faster_10_12 or args.extreme8 or args.extreme8_priority_clean else 'private EOT cadence, not take-to-release',
                        sources={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in sources.iterdir()})
        (args.output / 'build.json').write_text(json.dumps(metadata, indent=2) + '\n')


if __name__ == '__main__':
    main()
