"""Profile the real mixed RF/audio preparation synchronously, without Q."""
import argparse,cProfile,json,pstats,sys,time,io
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PySide6 import QtWidgets

ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from monitor.v20 import app as mod
from monitor.v20.history import SampleHistory
from monitor.v20.radio_stream import RadioTimeline
from monitor.v20.receiver.unoq_acquisition import Configuration
from monitor.v20.gpu_scene import install


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'diagnosticos/resultados_v20'):p.error('Use V20 diagnostics')
    out.mkdir(parents=True,exist_ok=False)
    restore=install(mod);qt=QtWidgets.QApplication([])
    with patch.object(mod,'usb_devices',return_value=[]):w=mod.SerialMonitorWindow()
    w.render_timer.stop();w.resize(1400,900);w.show();qt.processEvents()
    try:
        config=Configuration(8,2222222);n=2222222;rate=config.actual_rate;origin=16777216.
        w.applied_configuration=config;w.current_fs_hz=rate;w.current_dt_us=1e6/rate
        w.x_axis_time_mode=True;w.h_scale=n;w.h_pos=0;w.is_running=True
        w.trace_style_combo.setCurrentText('Rápido');w.detail_slider.setValue(100)
        w.selected_columns={c:c in ('CH1','RADIO') for c in w.known_columns}
        w.active_meas_channel='CH1';w.trigger_enabled=False;w.single_shot_armed=False
        rf=1.65+np.random.default_rng(812).uniform(-.5,.5,n)
        times=origin+np.arange(n)*(1e6/rate)
        for name,values in (('CH1',rf),('Tiempo (us)',times)):
            w.series[name]=SampleHistory(n);w.series[name].extend(values)
        w.sample_numbers=SampleHistory(n);w.sample_numbers.extend(np.arange(n));w.sample_counter=n
        w.radio_stream=RadioTimeline(output_rate=40000)
        w.radio_stream.append(1.65+.2*np.sin(np.arange(40000)*.2),None,first_time_us=origin)
        channels=('CH1','RADIO');w._update_curve_items(list(channels))
        def prepare():
            # At the current live FPS each new frame also refreshes measurements.
            w._last_measurement_update=0.
            w._render_mixed_temporal(channels,{'RADIO'})
        for _ in range(3):prepare();qt.processEvents()
        costs=[];profile=cProfile.Profile()
        for _ in range(20):
            before=time.perf_counter();prepare();costs.append((time.perf_counter()-before)*1000)
        profile.enable()
        for _ in range(10):prepare()
        profile.disable()
        stream=io.StringIO();pstats.Stats(profile,stream=stream).sort_stats('cumulative').print_stats(35)
        (out/'profile.txt').write_text(stream.getvalue())
        profile.dump_stats(str(out/'profile.pstats'))
        frame=w._visible_display_frame
        audio_times=w.radio_stream.series['Tiempo (us)'].window(0,40000)
        right=min(float(times[-1]),float(audio_times[-1]));left=right-n*1e6/rate
        exact={}
        for name,clock,values in (('CH1',times,rf),('RADIO',audio_times,w.radio_stream.series['RADIO'].window(0,40000))):
            a=np.searchsorted(clock,left,'left');b=np.searchsorted(clock,right,'right')
            exact[name]=bool(np.array_equal(frame[0][name],(clock[a:b]-left)*1.)
                             and np.array_equal(frame[1][name],values[a:b]))
        report=dict(median_ms=float(np.median(costs)),p95_ms=float(np.percentile(costs,95)),
            raw_counts={k:len(v) for k,v in frame[1].items()},gpu_frames=w.temporal_raster.gpu_frames,
            reference_exact=exact,raw_clock_unchanged=bool(np.array_equal(w.series['Tiempo (us)'].window(0,n),times)),
            owned_frames=w.temporal_raster.owned_frames,copied_frames=w.temporal_raster.copied_frames,
            renderer_error=w.temporal_raster.error_message,
            scope='Mixed preparation including history, GPU geometry, cursor snapshot and measurements. No acquisition/IPC or paint timing.')
        (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
    finally:w.close();qt.processEvents();restore()


if __name__=='__main__':main()
