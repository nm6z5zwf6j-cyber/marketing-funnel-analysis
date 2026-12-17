import csv
import sqlite3
from datetime import date, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parent
FIELDS = ('week', 'channel', 'visits', 'signups', 'orders', 'spend_cents', 'revenue_cents')
CHANNELS = {'email', 'organic', 'paid'}

def load(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError('unexpected columns')
        rows = list(reader)
    if not rows:
        raise ValueError('empty dataset')
    seen = set()
    for r in rows:
        if None in r or any(value is None for value in r.values()):
            raise ValueError('incorrect number of columns')
        week = date.fromisoformat(r['week'])
        if week.weekday() != 0 or week.isoformat() != r['week'] or r['channel'] not in CHANNELS:
            raise ValueError('invalid week or channel')
        for field in FIELDS[2:]:
            value = r[field]
            if not isinstance(value, str) or not value.isascii() or not value.isdigit():
                raise ValueError('expected non-negative integer')
            r[field] = int(value)
        if not r['orders'] <= r['signups'] <= r['visits'] or (not r['orders'] and r['revenue_cents']):
            raise ValueError('inconsistent funnel')
        key = (r['week'], r['channel'])
        if key in seen:
            raise ValueError('duplicate week and channel')
        seen.add(key)
    if len(rows) != len({r['week'] for r in rows}) * len(CHANNELS):
        raise ValueError('missing channel for a week')
    weeks = sorted({date.fromisoformat(r['week']) for r in rows})
    if any(b - a != timedelta(days=7) for a, b in zip(weeks, weeks[1:])):
        raise ValueError('missing week in observed interval')
    return rows

def summarize(rows):
    with sqlite3.connect(':memory:') as con:
        con.execute('CREATE TABLE funnel (week TEXT, channel TEXT, visits INTEGER, signups INTEGER, orders INTEGER, spend_cents INTEGER, revenue_cents INTEGER)')
        con.executemany('INSERT INTO funnel VALUES (:week,:channel,:visits,:signups,:orders,:spend_cents,:revenue_cents)', rows)
        return con.execute('''SELECT channel, COUNT(*), SUM(visits), SUM(signups), SUM(orders), SUM(spend_cents), SUM(revenue_cents), ROUND(100.0*SUM(signups)/NULLIF(SUM(visits),0),2), ROUND(100.0*SUM(orders)/NULLIF(SUM(visits),0),2), ROUND(1.0*SUM(revenue_cents)/NULLIF(SUM(spend_cents),0),2) FROM funnel GROUP BY channel ORDER BY channel''').fetchall()

def main():
    print('channel,weeks,visits,signups,orders,spend_cents,revenue_cents,signup_rate_pct,order_rate_pct,revenue_per_spend')
    for row in summarize(load(ROOT / 'data' / 'weekly_funnel.csv')):
        print(','.join('' if x is None else str(x) for x in row))

if __name__ == '__main__':
    main()
