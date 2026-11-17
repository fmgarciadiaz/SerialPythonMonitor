import unittest
from PySide6.QtCore import QLocale
from monitor.v20.number_format import measured_frequency


class MeasurementFrequencyFormatTests(unittest.TestCase):
    def test_high_khz_uses_one_decimal_in_spanish_locale(self):
        prior=QLocale()
        QLocale.setDefault(QLocale(QLocale.Language.Spanish,QLocale.Country.Argentina))
        try:
            self.assertEqual(measured_frequency(123456),'123,5 kHz')
            self.assertEqual(measured_frequency(99999),'100,0 kHz')
            self.assertEqual(measured_frequency(40000),'40,00 kHz')
            self.assertEqual(measured_frequency(999),'999,0 Hz')
        finally:QLocale.setDefault(prior)


if __name__=='__main__':unittest.main()
