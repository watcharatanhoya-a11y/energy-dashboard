import calendar
import json
import sys
from datetime import datetime
from pathlib import Path
from openpyxl import load_workbook


def extract(path, month):
    book = load_workbook(path, read_only=True, data_only=True)
    daily = {}
    try:
        for i, plant in enumerate(('AY1', 'RX2', 'RX3'), 1):
            rows = book[f'Rx-{i}'].values
            next(rows)
            dates = next(rows)
            columns = [(j, t.date().isoformat()) for j, t in enumerate(dates)
                       if isinstance(t, datetime) and t.strftime('%Y-%m') == month]
            expected = calendar.monthrange(*map(int, month.split('-')))[1]
            if len({d for _, d in columns}) != expected or len(columns) != expected:
                raise ValueError('Unexpected date headers')
            section = False
            for row in rows:
                if str(row[0]).replace(' ', '').upper() == 'GOODPASS':
                    section = True
                if section and row[2] == 'FACTORY':
                    break
            else:
                raise ValueError('Missing FACTORY')
            counts = []
            for j, day in columns:
                value = row[j]
                if value is None:
                    continue
                if not isinstance(value, (int, float)) or int(value) != value or value < 0:
                    raise ValueError('Invalid production count')
                daily.setdefault(day, {})[plant] = int(value)
                counts.append(value)
            if not counts or sum(counts) != row[7]:
                raise ValueError(f'Month-to-date mismatch for {plant}')
    finally:
        book.close()
    for record in daily.values():
        record['ALL'] = sum(record.values()) if len(record) == 3 else None
    return {'metric': 'good_pass_pcs', 'month': month, 'daily': daily}


if __name__ == '__main__':
    Path(sys.argv[3]).write_text(json.dumps(extract(sys.argv[1], sys.argv[2]), indent=2))
