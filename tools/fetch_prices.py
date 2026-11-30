"""Build the offline snapshot of aluminium prices that ships with the app.

The app fetches TGJU live in the visitor's browser; this file is only the
fallback for the first launch without internet (and for anyone whose network
blocks tgju.org). Run it whenever you want a fresher fallback:

    python -X utf8 tools/fetch_prices.py            # writes web/prices.json
    python -X utf8 tools/fetch_prices.py --test     # writes web/test/prices.json

Source endpoints (public, CORS-enabled):
  * summary-table-data/basemetal-aluminum  -> daily open/low/high/close history
  * summary-table-data/price_dollar_rl     -> USD/IRR rate for the rial estimate
"""

import argparse
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = 'https://api.tgju.org/v1/market/indicator/summary-table-data/%s?lang=fa&order_dir=desc&length=%d'
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; AlumMetalApp/1.0)', 'Accept': 'application/json'}

# Three calendar months of trading days is ~66 rows; ask for 130 so a holiday
# stretch can never leave the chart short.
MONTHS = 3
FETCH_ROWS = 130

TAG = re.compile(r'<[^>]+>')


def get_json(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode('utf-8'))


def number(cell):
    """TGJU sends formatted strings with <span> wrappers and thousands commas."""
    text = TAG.sub('', str(cell or '')).replace(',', '').replace('\u066c', '').strip()
    text = text.replace('\u066b', '.').replace('\u066b', '.')
    text = re.sub(r'[^0-9.\-]', '', text)
    if text in ('', '-', '.'):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def history(rows):
    """Rows arrive newest-first and hold: open, low, high, close, change, %, date, jalali."""
    out = []
    for row in rows:
        if not isinstance(row, list) or len(row) < 8:
            continue
        close = number(row[3])
        gregorian = str(row[6]).strip()
        if close is None or not gregorian:
            continue
        out.append({
            'd': gregorian.replace('/', '-'),
            'j': str(row[7]).strip(),
            'o': number(row[0]),
            'l': number(row[1]),
            'h': number(row[2]),
            'c': close,
        })
    out.sort(key=lambda item: item['d'])
    return out


def clip_months(rows, months=MONTHS):
    if not rows:
        return rows
    last = datetime.strptime(rows[-1]['d'], '%Y-%m-%d')
    first = last - timedelta(days=months * 31)
    return [row for row in rows if datetime.strptime(row['d'], '%Y-%m-%d') >= first]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--test', action='store_true', help='write web/test/prices.json instead')
    args = parser.parse_args()

    metal = get_json(API % ('basemetal-aluminum', FETCH_ROWS))
    rows = clip_months(history(metal.get('data') or []))
    if not rows:
        sys.exit('TGJU returned no usable aluminium history.')

    try:
        dollar_rows = get_json(API % ('price_dollar_rl', 1)).get('data') or []
        usd = number(dollar_rows[0][3]) if dollar_rows else None
    except Exception as error:  # the rate is a nicety, never a reason to fail
        print('warning: dollar rate unavailable (%s)' % error)
        usd = None

    payload = {
        'version': 1,
        'source': 'TGJU',
        'source_url': 'https://www.tgju.org/profile/basemetal-aluminum',
        'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'unit': 'USD per metric tonne',
        'usd_irr': usd,
        'history': rows,
    }

    target = os.path.join(ROOT, 'web', 'test' if args.test else '', 'prices.json')
    target = os.path.normpath(target)
    with open(target, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(payload, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write('\n')

    print('wrote %s' % target)
    print('  rows: %d  (%s .. %s)' % (len(rows), rows[0]['d'], rows[-1]['d']))
    print('  last close: %s USD/t' % rows[-1]['c'])
    print('  usd_irr: %s' % usd)


if __name__ == '__main__':
    main()
