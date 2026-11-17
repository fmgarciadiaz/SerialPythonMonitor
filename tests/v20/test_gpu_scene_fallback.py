import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock,patch
import numpy as np
from experiments.v20.gpu_scene.backend import SceneRaster
from monitor.v20.temporal_raster import TemporalRaster


class GpuSceneFallbackTests(unittest.TestCase):
    def test_reduced_detail_keeps_gpu_and_uses_requested_resolution(self):
        x=np.arange(100000,dtype=float);y=np.sin(x*.01);ys={'CH1':y}
        raster=object.__new__(SceneRaster)
        raster.owner=NS(plot_widget=NS(viewport=lambda:NS(isValid=lambda:True)),
            spectral=NS(mode=0),detail_slider=NS(value=lambda:50),
            trace_style_combo=NS(currentText=lambda:'Rápido'),auto_gap_cut=True,
            x_axis_time_mode=True,trace_mode='Escalón',channel_colors={'CH1':'#fff'},
            _radio_display_values=lambda channel,values:values,line_items={},scope_cursors=Mock())
        raster.context=lambda:(0,None,None,(0.,99999.,-2.,2.),300,500,1.,1.)
        raster.worker=None;raster.item=Mock();raster.gpu_item=Mock()
        raster.owned_frames=raster.copied_frames=raster.gpu_frames=raster.published=0
        self.assertTrue(raster.draw(x,ys,('CH1',)))
        self.assertEqual(raster.gpu_frames,1)
        self.assertLess(len(raster.gpu_item.publish.call_args.args[0][0][0]),5000)

    def test_live_gpu_skips_snapshot_when_cursors_are_off(self):
        x=np.arange(10000,dtype=float);y=np.sin(x*.01);ys={'CH1':y}
        cursors=NS(states=[NS(enabled=False),NS(enabled=False)],frame='old',update_frame=Mock())
        raster=object.__new__(SceneRaster)
        raster.owner=NS(plot_widget=NS(viewport=lambda:NS(isValid=lambda:True)),
            spectral=NS(mode=0),detail_slider=NS(value=lambda:100),is_running=True,
            trace_style_combo=NS(currentText=lambda:'Rápido'),auto_gap_cut=True,
            x_axis_time_mode=True,trace_mode='Escalón',channel_colors={'CH1':'#fff'},
            _radio_display_values=lambda channel,values:values,line_items={},scope_cursors=cursors)
        raster.context=lambda:(0,None,None,(0.,9999.,-2.,2.),1000,500,1.,1.)
        raster.worker=None;raster.item=Mock();raster.gpu_item=Mock()
        raster.owned_frames=raster.copied_frames=raster.gpu_frames=raster.published=0
        with patch.object(raster,'snapshot',side_effect=AssertionError('unexpected copy')):
            self.assertTrue(raster.draw(x,ys,('CH1',)))
        self.assertIsNone(raster.owner._visible_display_frame)
        self.assertIsNone(cursors.frame)
        cursors.update_frame.assert_not_called()

    def test_incremental_draw_keeps_complete_cursor_frame(self):
        from monitor.v20.incremental_extrema import IncrementalExtrema
        x=np.arange(20000,dtype=float);y=np.sin(x*.01);ys={'CH1':y}
        cache=IncrementalExtrema(64,400);cache.append(0,y)
        raster=object.__new__(SceneRaster)
        raster.owner=NS(plot_widget=NS(viewport=lambda:NS(isValid=lambda:True)),
            spectral=NS(mode=0),detail_slider=NS(value=lambda:100),
            trace_style_combo=NS(currentText=lambda:'Rápido'),auto_gap_cut=True,
            x_axis_time_mode=True,trace_mode='Escalón',channel_colors={'CH1':'#ffffff'},
            _radio_display_values=lambda channel,values:values,line_items={},scope_cursors=Mock(),
            _incremental_ch1=cache,_incremental_vt_frame=(x,ys,('CH1',),0))
        raster.context=lambda:(0,None,None,(0.,19999.,-2.,2.),100,500,1.,1.)
        raster.worker=None;raster.item=Mock();raster.gpu_item=Mock()
        raster.owned_frames=raster.copied_frames=raster.gpu_frames=raster.published=0
        self.assertTrue(raster.draw(x,ys,('CH1',)))
        self.assertEqual(raster.incremental_frames,1)
        frame=raster.owner._visible_display_frame
        self.assertEqual(len(frame[0]),len(x))
        self.assertEqual(len(frame[1]['CH1']),len(y))
        raster.owner.scope_cursors.update_frame.assert_called_once_with(*frame)
        prior=frame[1]['CH1'].copy();y[:]=42
        np.testing.assert_array_equal(frame[1]['CH1'],prior)

    def test_transferred_x_reused_while_y_is_copied(self):
        x=np.arange(10000,dtype=float);ring=np.sin(x*.01);ys={'CH1':ring}
        raster=object.__new__(SceneRaster)
        raster.owner=NS(plot_widget=NS(viewport=lambda:NS(isValid=lambda:True)),
            spectral=NS(mode=0),detail_slider=NS(value=lambda:100),
            trace_style_combo=NS(currentText=lambda:'Rápido'),auto_gap_cut=True,
            x_axis_time_mode=True,trace_mode='Escalón',channel_colors={'CH1':'#ffffff'},
            _radio_display_values=lambda channel,values:values,line_items={},scope_cursors=Mock(),
            _gpu_owned_x_frame=(x,ys,('CH1',)))
        raster.context=lambda:(0,None,None,(0.,9999.,-2.,2.),1000,500,1.,1.)
        raster.worker=None;raster.item=Mock();raster.gpu_item=Mock()
        raster.owned_frames=raster.copied_frames=raster.gpu_frames=raster.published=0
        self.assertTrue(raster.draw(x,ys,('CH1',)))
        frame=raster.owner._visible_display_frame
        self.assertIs(frame[0],x)
        self.assertFalse(x.flags.writeable)
        self.assertFalse(np.shares_memory(frame[1]['CH1'],ring))
        old=frame[1]['CH1'].copy();ring[:]=42
        np.testing.assert_array_equal(frame[1]['CH1'],old)

    def test_owned_snapshot_requires_exact_explicit_frame_identity(self):
        for authorized in (True,False):
            x=np.arange(10000,dtype=float);y=np.sin(x*.01);ys={'CH1':y}
            raster=object.__new__(SceneRaster)
            raster.owner=NS(plot_widget=NS(viewport=lambda:NS(isValid=lambda:True)),
                spectral=NS(mode=0),detail_slider=NS(value=lambda:100),
                trace_style_combo=NS(currentText=lambda:'Rápido'),auto_gap_cut=True,
                x_axis_time_mode=True,trace_mode='Escalón',channel_colors={'CH1':'#ffffff'},
                _radio_display_values=lambda channel,values:values,line_items={},scope_cursors=Mock(),
                _gpu_owned_display_frame=(x if authorized else x.copy(),ys,('CH1',)))
            raster.context=lambda:(0,None,None,(0.,9999.,-2.,2.),1000,500,1.,1.)
            raster.worker=None;raster.item=Mock();raster.gpu_item=Mock()
            raster.owned_frames=raster.copied_frames=raster.gpu_frames=raster.published=0
            self.assertTrue(raster.draw(x,ys,('CH1',)))
            frame=raster.owner._visible_display_frame
            self.assertIsNone(raster.owner._gpu_owned_display_frame)
            self.assertEqual(np.shares_memory(frame[1]['CH1'],y),authorized)
            self.assertEqual(raster.owned_frames,int(authorized))
            if authorized:
                self.assertFalse(y.flags.writeable)
            else:
                y[:]=42
                self.assertFalse(np.all(frame[1]['CH1']==42))

    def test_absolute_tick_roundoff_is_not_a_gap_but_real_step_is(self):
        from experiments.v20.gpu_scene.backend import prepare_trace
        x=(np.arange(100000.)*72+2700000000)*.00625;x-=x[0]
        y=np.ones(len(x));before=x.copy()
        self.assertIsNotNone(prepare_trace(x,y,0,x[-1],1000,True,True,.45,True))
        np.testing.assert_array_equal(x,before)
        for step in (.001,.45,5000):
            shifted=x.copy();shifted[50000:]+=step
            self.assertIsNone(prepare_trace(shifted,y,0,shifted[-1],1000,True,True,.45,True))

    def test_short_trace_keeps_full_samples_and_gaps(self):
        from experiments.v20.gpu_scene.backend import prepare_trace
        from monitor.v20.temporal_raster import prepare_vertices
        x=np.arange(100.)*25;y=np.sin(x);x[50:]+=5000;y[40]=np.nan
        original=(x.copy(),y.copy())
        actual=prepare_trace(x,y,0,100000,1000,True,True,25,True)
        expected=prepare_vertices(x,y,True,True,True,25,True)
        for a,b in zip(actual,expected):np.testing.assert_array_equal(a,b)
        for a,b in zip((x,y),original):np.testing.assert_array_equal(a,b)
        self.assertTrue(np.isnan(actual[1]).any())

    def test_large_irregular_clock_still_falls_back(self):
        from experiments.v20.gpu_scene.backend import prepare_trace
        x=np.arange(100000.);x[50000:]+=10000
        self.assertIsNone(prepare_trace(x,np.ones(len(x)),0,x[-1],1000,True,False,1,True))

    def test_opt_in_restores_classes_and_surface_policy(self):
        from PySide6 import QtGui
        from experiments.v20.gpu_scene.install import install
        class Plot:pass
        class Raster:pass
        module=NS(TemporalPlotWidget=Plot,TemporalRaster=Raster)
        interval=QtGui.QSurfaceFormat.defaultFormat().swapInterval()
        restore=install(module)
        try:
            self.assertIs(module.TemporalRaster,SceneRaster)
            self.assertTrue(issubclass(module.TemporalPlotWidget,Plot))
            self.assertEqual(QtGui.QSurfaceFormat.defaultFormat().swapInterval(),0)
        finally:restore()
        self.assertIs(module.TemporalPlotWidget,Plot)
        self.assertIs(module.TemporalRaster,Raster)
        self.assertEqual(QtGui.QSurfaceFormat.defaultFormat().swapInterval(),interval)

    def test_unsupported_context_style_or_size_uses_original_renderer(self):
        x=np.arange(100000.);ys={'CH1':np.ones(len(x))}
        for valid,mode,detail,style,size in (
                (False,0,100,'Rápido',100000),(True,1,100,'Rápido',100000),
                (True,0,100,'Suave',100000),
                (True,0,100,'Rápido',1)):
            raster=object.__new__(SceneRaster)
            raster.gpu_item=Mock();raster.fallback_frames=0
            raster.owner=NS(plot_widget=NS(viewport=lambda:NS(isValid=lambda:valid)),
                spectral=NS(mode=mode),detail_slider=NS(value=lambda:detail),
                trace_style_combo=NS(currentText=lambda:style))
            values={'CH1':ys['CH1'][:size]}
            with patch.object(TemporalRaster,'draw',return_value=False) as original:
                self.assertFalse(raster.draw(x[:size],values,('CH1',)))
                self.assertIs(original.call_args.args[1],values)
                raster.gpu_item.hide.assert_called_once()
                self.assertEqual(raster.fallback_frames,1)
        np.testing.assert_array_equal(ys['CH1'],np.ones(len(x)))


if __name__=='__main__':unittest.main()
