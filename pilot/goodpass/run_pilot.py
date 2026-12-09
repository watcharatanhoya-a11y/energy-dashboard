import hashlib
import io
import json
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
from goodpass import extract

credentials = Credentials.from_service_account_info(
    json.loads(os.environ['GOOGLE_PILOT_CREDENTIALS']), scopes=['https://www.googleapis.com/auth/drive'])
files = build('drive', 'v3', credentials=credentials).files()


def select_folder(setting, name):
    configured = os.environ.get(setting)
    if configured:
        return configured
    query = f"trashed=false and mimeType='application/vnd.google-apps.folder' and name='{name}'"
    page = files.list(q=query, fields='nextPageToken,files(id)').execute()
    candidates = page['files']
    if page.get('nextPageToken') or len(candidates) != 1:
        raise ValueError(f'Cannot select unique shared folder: {name}')
    folder = candidates[0]['id']
    return folder

def lookup(folder, name):
    query = f"'{folder}' in parents and name='{name}' and trashed=false"
    result = files.list(q=query, fields='nextPageToken,files(id,md5Checksum)').execute()
    matches = result['files']
    if len(matches) > 1 or result.get('nextPageToken'):
        raise ValueError('Ambiguous Drive filename')
    return matches[0] if matches else None

def sync_month(period, src):
    name = f'good-pass-{period}.json'
    dst = lookup(target, name)
    raw = files.get_media(fileId=src['id']).execute()
    if hashlib.md5(raw).hexdigest() != src['md5Checksum']:
        raise RuntimeError('Source changed during read')
    data = extract(io.BytesIO(raw), period)
    body = json.dumps(data, indent=2).encode()
    if dst:
        previous = json.loads(files.get_media(fileId=dst['id']).execute())
        for day, values in previous['daily'].items():
            for plant, value in values.items():
                if value is not None and data['daily'].get(day, {}).get(plant) is None:
                    raise ValueError('Incomplete replacement workbook')
    if dst and dst['md5Checksum'] == hashlib.md5(body).hexdigest():
        print(f'{period}: unchanged, skipped write')
    else:
        media = MediaIoBaseUpload(io.BytesIO(body), mimetype='application/json')
        if dst:
            saved = files.update(fileId=dst['id'], media_body=media).execute()
        else:
            saved = files.create(body={'name':name,'parents':[target]}, media_body=media).execute()
        if files.get_media(fileId=saved['id']).execute() != body:
            raise RuntimeError('Destination verification failed')
        print(f'{period}: write verified')
def source_months():
    token = None
    months = {}
    while True:
        page = files.list(q=f"'{source}' in parents and trashed=false", pageToken=token,
                          fields='nextPageToken,files(id,name,md5Checksum)').execute()
        for item in page['files']:
            match = re.fullmatch(r'HOLT Rx Daily result (\d{4})(0[1-9]|1[0-2])\.xlsx', item['name'])
            if match:
                month = '-'.join(match.groups())
                if month in months:
                    raise ValueError(f'Duplicate input workbook for {month}')
                months[month] = item
        token = page.get('nextPageToken')
        if not token:
            return months

source = select_folder('GOODPASS_SOURCE_FOLDER', 'RX Production output')
target = select_folder('GOODPASS_PILOT_FOLDER', 'Good Pass Pilot')
if source == target:
    raise ValueError('Source and pilot folders must differ')
months = source_months()
current = datetime.now(ZoneInfo('Asia/Bangkok')).strftime('%Y-%m')
if current not in months:
    print(f'{current}: waiting for workbook')
failures = []
for month, item in sorted(months.items()):
    try:
        sync_month(month, item)
    except Exception as error:
        print(f'{month}: verification failed ({type(error).__name__})')
        failures.append(month)
if failures:
    raise RuntimeError('Failed months: ' + ', '.join(failures))
