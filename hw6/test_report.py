import importlib
import sys
import tempfile
import tracemalloc
import unittest
from pathlib import Path


module = importlib.import_module(sys.argv[1] if len(sys.argv) > 1 else 'report_fixed')


class ReportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'orders.txt'
        self.path.write_text('anna,100\nbob,50\n\nanna,700\nkate,300\nbob,30\n',
                             encoding='utf-8')

    def test_read_orders(self):
        orders = list(module.read_orders(self.path))
        self.assertEqual(len(orders), 5)
        self.assertEqual(orders[0], ['anna', '100'])

    def test_totals_for_non_adjacent_orders(self):
        orders = [['anna', '100'], ['bob', '50'], ['anna', '700']]
        self.assertEqual(module.totals_by_user(orders), {'anna': 800.0, 'bob': 50.0})

    def test_no_large_orders(self):
        self.assertFalse(module.has_large_orders([['anna', '1000']]))
        self.assertTrue(module.has_large_orders([['anna', '1001']]))

    def test_vip_without_limit(self):
        with self.assertWarns(UserWarning):
            result = module.vip_over_limit({'anna': 800, 'kate': 300},
                                           ['anna', 'kate'], [500])
        self.assertEqual(result, ['anna'])

    def test_last_orders_memory(self):
        self.path.write_text('anna,100\n' * 40_000, encoding='utf-8')
        tracemalloc.start()
        try:
            result = module.last_orders(self.path, 3)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()

        self.assertEqual(result, ['anna,100'] * 3)
        self.assertLess(peak, 1_000_000)

    def test_report_does_not_exhaust_orders_before_totals(self):
        # Подменяем чтение, чтобы проверить сам отчёт независимо от ошибки открытия файла.
        orders = [['anna', '100'], ['bob', '50'], ['anna', '700'],
                  ['kate', '300'], ['bob', '30']]

        def read_test_orders(path):
            return iter(orders)

        original_read_orders = module.read_orders
        module.read_orders = read_test_orders
        try:
            result = module.build_report(self.path, ['anna', 'bob'], [500, 10])
        finally:
            module.read_orders = original_read_orders

        self.assertEqual(result, {
            'orders': 5,
            'totals': {'anna': 800.0, 'bob': 80.0, 'kate': 300.0},
            'has_large': False,
            'vip_over_limit': ['anna', 'bob'],
            'last': ['anna,700', 'kate,300', 'bob,30'],
        })

    def test_zero_last_orders(self):
        self.assertEqual(module.last_orders(self.path, 0), [])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
