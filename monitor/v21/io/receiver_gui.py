"""Queued Qt wiring for one receiver session."""
import time

from PySide6 import QtCore


class GuiCallbackBridge(QtCore.QObject):
    """Give worker callbacks an explicit GUI-thread QObject receiver in PySide."""
    posted=QtCore.Signal(object,object)

    def __init__(self,parent):
        super().__init__(parent)
        self.posted.connect(self.deliver,QtCore.Qt.ConnectionType.QueuedConnection)

    @QtCore.Slot(object,object)
    def deliver(self,callback,args):
        callback(*args)

    def connect_signal(self,signal,callback):
        # This small adapter may run in the emitter thread; it only emits.
        signal.connect(lambda *args:self.posted.emit(callback,args),
                       QtCore.Qt.ConnectionType.DirectConnection)

def prepare_receiver_session(window, worker):
    """Wire a receiver thread without starting it before the GUI is ready."""
    thread = QtCore.QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    bridge = GuiCallbackBridge(window)
    bridge.connect_signal(worker.batch_ready,lambda batch:window._deliver_worker_batch(worker,batch))
    bridge.connect_signal(worker.headers_detected,lambda headers:window._from_worker(worker,window.on_headers_detected,headers))
    bridge.connect_signal(worker.status_changed,lambda text:window._from_worker(worker,window._set_connection_status,text))
    bridge.connect_signal(worker.output_confirmed,lambda mode,r4:window._from_worker(worker,window._output_confirmed,mode,r4))
    bridge.connect_signal(worker.acquisition_confirmed,lambda bits,rate:window._from_worker(worker,window._acquisition_confirmed,bits,rate))
    bridge.connect_signal(worker.trace_configuration_ready,lambda event:window._from_worker(worker,window._trace_configuration_installed,worker,event))
    bridge.connect_signal(worker.generator_confirmed,lambda reply:window._from_worker(worker,window._generator_confirmed,reply))
    bridge.connect_signal(worker.instrument_confirmed,lambda identity:window._from_worker(worker,window.spectral.bode.set_instrument,identity))
    bridge.connect_signal(worker.wav_confirmed,lambda reply:window._from_worker(worker,window._wav_confirmed,reply))
    bridge.connect_signal(worker.wav_preview_ready,lambda path,rate:window._from_worker(worker,window._wav_preview_ready,path,rate))
    bridge.connect_signal(worker.switching,lambda pending:window._from_worker(worker,window._set_output_pending,pending))
    bridge.connect_signal(worker.error_occurred,lambda text:window._from_worker(worker,window._on_worker_error,text))
    bridge.connect_signal(worker.shutdown_confirmed,lambda ok,text:window._from_worker(worker,window._output_shutdown_result,ok,text))
    worker.finished.connect(thread.quit)
    worker.finished.connect(worker.deleteLater)
    bridge.connect_signal(thread.finished, lambda: window._receiver_thread_finished(thread))
    return thread, bridge


def request_receiver_shutdown(window, *, retry):
    """Request a nonblocking stop and retain the session until its thread ends."""
    worker, thread = window.serial_worker, window.serial_thread
    if worker is not None:
        worker.stop()
    if thread is not None and thread.isRunning():
        thread.quit()
        now = time.monotonic()
        if not hasattr(window, '_disconnect_started'):
            window._disconnect_started = now
        if retry and not window._disconnect_retry_pending:
            window._disconnect_retry_pending = True
            window._disconnect_retry_timer.start(100)
        if now - window._disconnect_started > 15:
            return 'Desconexión demorada; estado del Q sin confirmar. Esperando worker…'
        return 'Desconectando Q; esperando apagado de salida…'

    window._disconnect_retry_timer.stop()
    window._disconnect_retry_pending = False
    if thread is not None:
        thread.deleteLater()
        window.serial_thread = None
    bridge = getattr(window, '_worker_gui_bridge', None)
    if bridge is not None:
        bridge.deleteLater()
        window._worker_gui_bridge = None
    if hasattr(window, '_disconnect_started'):
        del window._disconnect_started
    window.serial_worker = None
    return None
