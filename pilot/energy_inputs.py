"""Validate Gulf and SolarEdge exports in memory before writing to a pilot dataset."""
import csv
import io
from datetime import datetime, timedelta
from decimal import Decimal
from openpyxl import load_workbook
import xlrd

QUARTER = timedelta(minutes=15)
DAY = timedelta(days=1)


def unique(values, timestamp, value):
    if values.setdefault(timestamp, value) != value:
        raise ValueError(f'Conflicting readings at {timestamp}')


def grid(profile, tou):
    workbook = load_workbook(io.BytesIO(profile), read_only=True, data_only=True)
    meter = {}
    try:
        rows = iter(workbook.active.values)
        header = next(rows)
        col = header.index('Last Energy Read\n+A (kWh)')
        for row in rows:
            if isinstance(row[0], datetime):
                unique(meter, row[0], Decimal(str(row[col])))
    finally:
        workbook.close()
    hourly = {}
    for start in sorted(meter):
        if start.minute or start.second:
            continue
        stamps = [start + n * QUARTER for n in range(5)]
        if all(stamp in meter for stamp in stamps):
            readings = [meter[stamp] for stamp in stamps]
            if readings != sorted(readings):
                raise ValueError('Meter reset within hour')
            hourly[start] = round(readings[-1] - readings[0], 2)
    book = xlrd.open_workbook(file_contents=tou)
    sheet = book.sheet_by_index(0)
    if sheet.cell_value(0, 7) != 'Total kWh':
        raise ValueError('Unexpected TOU schema')
    daily = {}
    for n in range(2, sheet.nrows):
        row = sheet.row_values(n)
        if not isinstance(row[0], float) or row[7] == '':
            continue
        start = xlrd.xldate_as_datetime(row[0], book.datemode)
        end = min(start + DAY, max(meter))
        total = Decimal(str(row[7]))
        if end <= start or start not in meter or end not in meter:
            continue
        if abs(sum(row[4:7]) - float(total)) > .015 or abs(meter[end]-meter[start]-total) > Decimal('.015'):
            raise ValueError(f'TOU discrepancy at {start}')
        unique(daily, start, (round(total, 2), end, end == start + DAY))
    return hourly, daily


def solar(content, daily_export=False):
    values = {}
    for row in csv.DictReader(io.StringIO(content.decode('utf-8-sig'))):
        t = datetime.strptime(row['Measurement Time'], '%b %d, %Y %I:%M %p')
        value = Decimal(row['Production (MWh)']) * 1000
        if not value.is_finite() or value < 0 or t.minute % 15:
            raise ValueError(f'Invalid production reading at {t}')
        unique(values, t, value)
    if daily_export:
        if any(t.hour or t.minute for t in values):
            raise ValueError('Unexpected timestamp for daily export')
        return values
    hourly = {}
    for start in sorted(values):
        if start.minute:
            continue
        stamps = [start + n * QUARTER for n in range(4)]
        if all(t in values for t in stamps):
            hourly[start] = sum(values[t] for t in stamps)
    return hourly
