import csv
import tempfile
import unittest
from pathlib import Path
from analyze import FIELDS, ROOT, load, summarize

class FunnelTests(unittest.TestCase):
    def test_fixture_totals_and_weighted_rates(self):
        result = {r[0]: r for r in summarize(load(ROOT / 'data' / 'weekly_funnel.csv'))}
        self.assertEqual(result['email'], ('email',4,3500,700,157,50000,785000,20.0,4.49,15.7))
        self.assertEqual(result['organic'], ('organic',4,5400,553,108,0,540000,10.24,2.0,None))
        self.assertEqual(result['paid'], ('paid',4,8400,962,176,420000,880000,11.45,2.1,2.1))

    def write_rows(self, rows):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'data.csv'
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_duplicate_and_missing_channel(self):
        rows = load(ROOT / 'data' / 'weekly_funnel.csv')
        for changed in (rows + [rows[0]], rows[1:]):
            with self.assertRaises(ValueError):
                load(self.write_rows(changed))

    def test_complete_missing_week_is_rejected(self):
        rows = load(ROOT / 'data' / 'weekly_funnel.csv')
        rows = [r for r in rows if r['week'] != '2026-01-12']
        with self.assertRaisesRegex(ValueError, 'missing week'):
            load(self.write_rows(rows))

    def test_malformed_csv_rows_are_rejected(self):
        original = (ROOT / 'data' / 'weekly_funnel.csv').read_text(encoding='utf-8-sig').splitlines()
        for line in (original[1] + ',unexpected', original[1].rsplit(',', 1)[0]):
            with self.subTest(line=line), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'data.csv'
                path.write_text('\n'.join([original[0], line] + original[2:]) + '\n', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'incorrect number of columns'):
                    load(path)

    def test_invalid_funnel(self):
        for field, value in [('orders','99999'), ('spend_cents','-1'), ('week','2026-01-06')]:
            rows = load(ROOT / 'data' / 'weekly_funnel.csv')
            rows[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                load(self.write_rows(rows))

    def test_zero_denominators(self):
        rows = load(ROOT / 'data' / 'weekly_funnel.csv')
        for row in rows:
            if row['channel'] == 'organic':
                row.update(visits=0, signups=0, orders=0, revenue_cents=0)
        result = {r[0]:r for r in summarize(rows)}['organic']
        self.assertEqual(result[-3:], (None,None,None))

if __name__ == '__main__':
    unittest.main()
