import unittest

import numpy as np

from monitor.v20.display_snapshot import freeze_owned_frame
from monitor.v20.history import SampleHistory


class DisplaySnapshotTests(unittest.TestCase):
    def test_copied_windows_are_frozen_and_mappings_independent(self):
        history = SampleHistory(5)
        history.extend([1, 2, 3, 4, 5, 6])
        x = history.window(0, 5)
        y = history.window(0, 5)
        xs = {'a': x, 'b': x}
        ys = {'a': y, 'b': history.window(0, 5)}
        frame = freeze_owned_frame(xs, ys, ['a', 'b'])
        self.assertIsNotNone(frame)
        frozen_x, frozen_y, channels = frame
        self.assertEqual(channels, ('a', 'b'))
        self.assertIs(frozen_x['a'], frozen_x['b'])
        for array in [*frozen_x.values(), *frozen_y.values()]:
            self.assertFalse(np.shares_memory(array, history.data))
            with self.assertRaises(ValueError):
                array[0] = 10
        xs.clear()
        ys['a'] = np.zeros(5)
        self.assertIs(frozen_x['a'], x)
        self.assertIs(frozen_y['a'], y)
        history.append(7)
        np.testing.assert_array_equal(y, [2, 3, 4, 5, 6])

    def test_common_x(self):
        x, y = np.arange(3, dtype=float), np.arange(3, dtype=float)
        frame = freeze_owned_frame(x, {'a': y}, ['a'])
        self.assertIs(frame[0], x)
        self.assertFalse(x.flags.writeable)

    def test_invalid_never_freezes_partially(self):
        for invalid in (np.arange(6., dtype=float)[::2],
                        np.arange(3, dtype=np.float32), [1., 2., 3.],
                        np.arange(4., dtype=float)):
            with self.subTest(invalid=invalid):
                x = np.arange(3., dtype=float)
                good = np.arange(3., dtype=float)
                self.assertIsNone(freeze_owned_frame(x, {'a': good, 'b': invalid}, ['a', 'b']))
                self.assertTrue(x.flags.writeable)
                self.assertTrue(good.flags.writeable)
                if isinstance(invalid, np.ndarray):
                    self.assertTrue(invalid.flags.writeable)

    def test_missing_key_and_noncontiguous_view(self):
        x, y = np.arange(3.), np.arange(3.)
        self.assertIsNone(freeze_owned_frame({'a': x}, {'b': y}, ['a']))
        self.assertTrue(x.flags.writeable and y.flags.writeable)
        view = np.arange(3.).view()
        self.assertIsNone(freeze_owned_frame(view, {'a': y}, ['a']))
        self.assertTrue(view.flags.writeable and y.flags.writeable)


if __name__ == '__main__':
    unittest.main()
