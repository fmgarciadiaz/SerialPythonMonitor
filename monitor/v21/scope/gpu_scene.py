"""Opt-in experimental GPU temporal renderer; normal startup remains CPU."""
import math
import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore,QtGui,QtWidgets,QtOpenGLWidgets
from monitor.v21.scope.temporal_raster import TemporalRaster,reduce_dense_trace,prepare_vertices,_uniform_clock
from pyqtgraph.graphicsItems.PlotCurveItem import arrayToLineSegments
from monitor.v21.scope.display_snapshot import freeze_owned_frame,freeze_owned_x_frame


def frame_budget_interval(paint_ms,prepare_ms):
    """Reserve half of GUI time for delivery/input; reject unmeasured costs."""
    if (not math.isfinite(paint_ms) or not math.isfinite(prepare_ms)
            or paint_ms<0 or prepare_ms<=0):return None
    return max(16,min(500,math.ceil((paint_ms+prepare_ms)/.5)))


def prepare_trace(x,y,xmin,xmax,pixels,gap_cut,time_mode,dt,step):
    # Input timestamps may have lost a few femtoseconds before origin removal.
    # 1e-6 microseconds is 1 ps, far below a 6.25 ns hardware clock tick.
    reduced=reduce_dense_trace(x,y,xmin,xmax,pixels,gap_cut,time_mode,dt,
                               clock_roundoff=1e-6 if time_mode else 0.)
    if reduced is not None:
        return prepare_vertices(*reduced,step,gap_cut,time_mode,dt,False)
    # A short audio timeline needs no reduction. Preserve all of its samples
    # and normal gap detection without forcing the dense RF trace to CPU.
    if len(x)<TemporalRaster.MIN_POINTS:
        return prepare_vertices(x,y,step,gap_cut,time_mode,dt,True)
    return None


def prepare_incremental_trace(cache,start,x,y,xmin,xmax,pixels,gap_cut,time_mode,dt,step):
    """CH1 long roll; keep the original complete clock validation."""
    n=len(x)
    if n<=pixels*4 or len(y)!=n or xmax<=xmin or not np.isfinite(x).all():return None
    spacing=(float(x[-1])-float(x[0]))/(n-1)
    if spacing<=0 or not np.isfinite(spacing):return None
    tolerance=max(1e-6 if time_mode else 0.,1e-9+1e-9*abs(spacing),
                  2*abs(float(np.spacing(max(abs(float(x[0])),abs(float(x[-1])))))))
    if not _uniform_clock(x,spacing,tolerance):return None
    threshold=(max(3.*dt,1500.) if dt>0 else 2000.) if time_mode else 2.
    if gap_cut and spacing>threshold:return None
    left=max(0,int(np.searchsorted(x,xmin,side='left'))-1)
    right=min(n,int(np.searchsorted(x,xmax,side='right'))+1)
    indices=cache.display_indices(start+left,y[left:right],pixels)
    if indices is None:return None
    indices=indices+left
    return prepare_vertices(x[indices],y[indices],step,gap_cut,time_mode,dt,False)


def restore_cpu_viewport(owner):
    """One-way experimental fallback; preserve counters and mouse filters.

    Existing item signals capture the old viewport. Share its counter state
    instead of wrapping addItem a second time or disconnecting unrelated slots.
    This bounded alias permits one return to CPU, not repeated backend cycling.
    """
    plot=owner.plot_widget;old=plot.viewport();fps=owner._display_fps
    if not isinstance(old,QtOpenGLWidgets.QOpenGLWidget):return old
    state=fps.views[old]
    old.removeEventFilter(fps);old.removeEventFilter(owner.scope_cursors)
    plot.setViewport(QtWidgets.QWidget())
    current=plot.viewport();fps.views[current]=state
    # Swapping the viewport can leave PyQtGraph's scene at its previous size
    # until the enclosing window is resized, especially on the first frame.
    plot.resizeEvent(None)
    current.update()
    current.installEventFilter(fps);current.installEventFilter(owner.scope_cursors)
    current.setMouseTracking(True)
    for name in ('bottom','left'):
        axis=plot.getAxis(name);axis.cache_static_paint=True;axis._static_axis_cache=None
    return current


class TraceItem(pg.GraphicsObject):
    sigDataChanged=QtCore.Signal()
    def __init__(self):
        super().__init__();self.rect=QtCore.QRectF();self.traces=[];self.draws=0
        self.setZValue(0)

    def boundingRect(self):return self.rect

    def publish(self,traces,rect,dpr):
        self.prepareGeometryChange();self.traces=traces;self.dpr=dpr
        self.rect=QtCore.QRectF(rect[0],rect[2],rect[1]-rect[0],rect[3]-rect[2])
        self.show();self.update();self.sigDataChanged.emit()

    def paint(self,painter,*args):
        transform=painter.deviceTransform();dpr=self.dpr
        painter.save()
        try:
            painter.resetTransform()
            painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing,False)
            for x,y,color in self.traces:
                # Work in physical pixels after the actual scene transform.
                xp=(np.floor(transform.m11()*x+transform.m21()*y+transform.dx())+.5)/dpr
                yp=(np.floor(transform.m12()*x+transform.m22()*y+transform.dy())+.5)/dpr
                pen=pg.mkPen(color,width=dpr);pen.setCosmetic(True);painter.setPen(pen)
                painter.drawLines(*arrayToLineSegments(xp,yp,'finite',True).drawargs())
            self.draws+=1
        finally:painter.restore()


class SceneRaster(TemporalRaster):
    accepts_owned_frames=True
    use_frame_budget=False
    def __init__(self,owner):
        super().__init__(owner)
        self.gpu_item=TraceItem();owner.plot_widget.addItem(self.gpu_item,ignoreBounds=True)
        self.gpu_item.hide();self.gpu_frames=0;self.fallback_frames=0
        self.owned_frames=0;self.copied_frames=0

    def invalidate(self):
        super().invalidate()
        if hasattr(self,'gpu_item'):self.gpu_item.hide()

    def frame_interval(self,paint_ms,prepare_ms):
        if not self.use_frame_budget or not self.gpu_item.isVisible():return None
        return frame_budget_interval(paint_ms,prepare_ms)

    def draw(self,xs,ys,channels):
        o=self.owner;viewport=o.plot_widget.viewport()
        owned=getattr(o,'_gpu_owned_display_frame',None)
        o._gpu_owned_display_frame=None
        owned_x=getattr(o,'_gpu_owned_x_frame',None)
        o._gpu_owned_x_frame=None
        incremental=getattr(o,'_incremental_vt_frame',None)
        o._incremental_vt_frame=None
        if (isinstance(viewport,QtOpenGLWidgets.QOpenGLWidget) and o.spectral.mode==0
                and (not viewport.isValid() or o.trace_style_combo.currentText()!='Rápido')):
            self.gpu_item.hide();restore_cpu_viewport(o)
            viewport=o.plot_widget.viewport()
        eligible=(getattr(viewport,'isValid',lambda:False)() and o.spectral.mode==0
                  and o.trace_style_combo.currentText()=='Rápido'
                  and sum(len(ys.get(c,())) for c in channels)>=2)
        if not eligible:
            self.gpu_item.hide();self.fallback_frames+=1
            return super().draw(xs,ys,channels)
        ctx=self.context();xmin,xmax,ymin,ymax=ctx[3];traces=[]
        for channel in channels:
            x=xs.get(channel,()) if isinstance(xs,dict) else xs;y=ys.get(channel,())
            if not len(x) or len(x)!=len(y):continue
            prepared=None
            if (channel=='CH1' and incremental is not None and xs is incremental[0]
                    and ys is incremental[1] and tuple(channels)==incremental[2]):
                prepared=prepare_incremental_trace(o._incremental_ch1,incremental[3],x,y,xmin,xmax,ctx[4],
                    o.auto_gap_cut,o.x_axis_time_mode,ctx[-1],o.trace_mode=='Escalón')
                if prepared is not None:self.incremental_frames=getattr(self,'incremental_frames',0)+1
            if prepared is None:
                prepared=prepare_trace(x,y,xmin,xmax,ctx[4],
                    o.auto_gap_cut,o.x_axis_time_mode,ctx[-1],o.trace_mode=='Escalón')
            if prepared is None:
                self.gpu_item.hide();self.fallback_frames+=1
                return super().draw(xs,ys,channels)
            x,y=prepared
            traces.append((x,y,o.channel_colors[channel]))
        if self.worker is not None:self.worker.close();self.worker=None
        for curve in o.line_items.values():
            if curve.xData is not None and len(curve.xData):
                curve.setData([], [])
        self.item.hide();self.active=True
        # A live GPU frame needs a full immutable cursor snapshot only while a
        # cursor is enabled. STOP retains the existing capture behavior.
        states=getattr(o.scope_cursors,'states',None)
        if (getattr(o,'is_running',False) and isinstance(states,(list,tuple))
                and not any(state.enabled for state in states)):
            o._visible_display_frame=None
            o.scope_cursors.frame=None
            self.gpu_item.publish(traces,(xmin,xmax,ymin,ymax),ctx[6])
            self.context_at_publish=ctx;self.gpu_frames+=1;self.published+=1
            return True
        # Preserve the same immutable full-resolution frame for cursor readings.
        frame=None
        if owned is not None and xs is owned[0] and ys is owned[1] and tuple(channels)==owned[2]:
            frame=freeze_owned_frame(xs,ys,channels)
        if frame is None and owned_x is not None and xs is owned_x[0] and ys is owned_x[1] and tuple(channels)==owned_x[2]:
            frame=freeze_owned_x_frame(xs,ys,channels,owned_x[3] if len(owned_x)>3 else ())
        if frame is None:
            frame=self.snapshot(xs,ys,channels);self.copied_frames+=1
        else:self.owned_frames+=1
        o._visible_display_frame=frame;o.scope_cursors.update_frame(*frame)
        self.gpu_item.publish(traces,(xmin,xmax,ymin,ymax),ctx[6])
        self.context_at_publish=ctx;self.gpu_frames+=1;self.published+=1
        return True

    def close(self):
        self.gpu_item.hide();super().close()


def install(module):
    old_plot,old_raster=module.TemporalPlotWidget,module.TemporalRaster
    old_format=QtGui.QSurfaceFormat.defaultFormat()
    fmt=QtGui.QSurfaceFormat(old_format);fmt.setSwapInterval(0)
    QtGui.QSurfaceFormat.setDefaultFormat(fmt)
    class GpuPlot(old_plot):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            self.setViewport(QtOpenGLWidgets.QOpenGLWidget())
            self.setViewportUpdateMode(QtWidgets.QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
    module.TemporalPlotWidget=GpuPlot;module.TemporalRaster=SceneRaster
    def restore():
        module.TemporalPlotWidget=old_plot;module.TemporalRaster=old_raster
        QtGui.QSurfaceFormat.setDefaultFormat(old_format)
    return restore
