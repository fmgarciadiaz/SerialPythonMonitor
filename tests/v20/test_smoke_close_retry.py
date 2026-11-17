import unittest
from types import SimpleNamespace as NS
from tools.gui_live_smoke_v20 import finish_released_close


class CloseRetryTests(unittest.TestCase):
    def window(self):
        w=NS(serial_worker=None,serial_thread=None,_close_pending=True,
             _preparing_disconnect=False,_q_preparation=None,visible=False,calls=0)
        w.isVisible=lambda:w.visible
        def close():w.calls+=1;w._close_pending=False;w.visible=False
        w.close=close
        return w

    def test_retry_final_close_after_release(self):
        w=self.window()
        self.assertTrue(finish_released_close(w));self.assertEqual(w.calls,1)
        self.assertTrue(finish_released_close(w));self.assertEqual(w.calls,1)

    def test_never_retry_while_hardware_owner_or_loader_is_running(self):
        for field,value in [('serial_worker',object()),('serial_thread',NS(isRunning=lambda:True)),
                            ('_preparing_disconnect',True),('_q_preparation',NS(isRunning=lambda:True))]:
            w=self.window();setattr(w,field,value)
            self.assertFalse(finish_released_close(w));self.assertEqual(w.calls,0)


if __name__=='__main__':unittest.main()
