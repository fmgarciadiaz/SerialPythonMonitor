import unittest
from unittest.mock import Mock
from monitor.v20.local_files import require_local

class LocalFilesTests(unittest.TestCase):
    def test_resident_files_never_start_a_downloader(self):
        request=Mock();require_local(['local'],platform='darwin',cold=lambda p:[],request=request)
        request.assert_not_called()
    def test_download_completes_before_reads_are_allowed(self):
        request=Mock();cold=Mock(side_effect=[['cold'],[]])
        require_local(['cold'],platform='darwin',cold=cold,request=request,sleep=lambda _:None)
        request.assert_called_once_with(['cold'])
    def test_timeout_is_explicit_and_bounded_without_reset(self):
        ticks=iter([0.,0.,1.]);request=Mock()
        with self.assertRaisesRegex(RuntimeError,'El Q no se reinició'):
            require_local(['cold'],timeout=.5,platform='darwin',cold=lambda p:p,request=request,clock=lambda:next(ticks),sleep=lambda _:None)
    def test_downloader_error_does_not_silently_read_cloud_files(self):
        with self.assertRaisesRegex(RuntimeError,'no se pudo solicitar'):
            require_local(['cold'],platform='darwin',cold=lambda p:p,request=Mock(side_effect=OSError('denied')))
    def test_other_platform_needs_no_macos_command(self):
        request=Mock();cold=Mock()
        require_local(['any'],platform='linux',cold=cold,request=request)
        cold.assert_not_called();request.assert_not_called()

if __name__=='__main__':unittest.main()
