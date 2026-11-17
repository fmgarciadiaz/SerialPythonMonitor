import unittest
from tools.probe_radio_poll_v20 import scene_assertions


class GpuLiveAssertions(unittest.TestCase):
    def stages(self):
        return [dict(stage='periodic',exposed=True,gpu_scene_visible=True,
                     gpu_scene_frames=n,radio_playing_seconds=i*5.) for i,n in enumerate((10,20,30))]

    def test_live_progress_passes_but_cpu_fallback_and_occlusion_do_not(self):
        self.assertTrue(all(scene_assertions(dict(stages=self.stages())).values()))
        for change in (dict(gpu_scene_visible=False),dict(gpu_scene_frames=20),dict(exposed=False)):
            rows=self.stages();rows[-1].update(change)
            self.assertFalse(all(scene_assertions(dict(stages=rows)).values()))
        self.assertFalse(all(scene_assertions(dict(stages=[])).values()))


if __name__=='__main__':unittest.main()
