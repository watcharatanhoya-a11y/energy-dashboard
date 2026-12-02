from datetime import datetime, timedelta, timezone
import json
import os
import re
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit
import urllib.request


def download_json_from_gdrive(file_id: str, label: str):
  url = f"https://drive.google.com/uc?export=download&id={file_id}"
  print(f"กำลังดึงข้อมูล {label} จาก Google Drive...")
  req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
  with urllib.request.urlopen(req, timeout=60) as response:
    raw_content = response.read().decode("utf-8")

  try:
    return json.loads(raw_content)
  except json.JSONDecodeError:
    raise ValueError(
        f"ไม่สามารถแปลงข้อมูล {label} เป็น JSON ได้"
        " กรุณาตรวจสอบว่าแชร์ไฟล์เป็นสาธารณะและรูปแบบถูกต้องแล้ว"
    )


class FolderLinks(HTMLParser):
  def __init__(self):
    super().__init__()
    self.files = {}
    self.href = None
    self.label = []

  def handle_starttag(self, tag, attrs):
    if tag == "a":
      self.href = dict(attrs).get("href")
      self.label = []

  def handle_data(self, data):
    if self.href:
      self.label.append(data)

  def handle_endtag(self, tag):
    if tag != "a" or not self.href:
      return
    url = urlsplit(self.href)
    self.href = None
    if url.hostname != "drive.google.com":
      return
    match = re.search(r"/file/d/([A-Za-z0-9_-]+)", url.path)
    file_id = match[1] if match else parse_qs(url.query).get("id", [""])[0]
    name = "".join(self.label).strip()
    if re.fullmatch(r"data-\d{4}-\d{2}\.json", name) and re.fullmatch(r"[A-Za-z0-9_-]+", file_id):
      self.files.setdefault(name, set()).add(file_id)


summary_file_id = os.environ.get("GDRIVE_SUMMARY_FILE_ID", "").strip()

bkk_tz = timezone(timedelta(hours=7))
now_bkk = datetime.now(bkk_tz)
period = now_bkk.strftime("%Y-%m")
month_filename = f"data-{period}.json"

# 1. ดึงและบันทึกไฟล์รายเดือนปัจจุบัน data-YYYY-MM.json
folder_url = "https://drive.google.com/embeddedfolderview?id=1tivdnNblC4bJbieutlbVKxNPcTG-DkSv"
listing = FolderLinks()
with urllib.request.urlopen(folder_url, timeout=60) as response:
  listing.feed(response.read().decode("utf-8"))
if not listing.files:
  raise ValueError("Cannot read monthly files from the shared Drive folder")
ids = listing.files.get(month_filename, set())
if len(ids) > 1:
  raise ValueError(f"Duplicate files in Drive: {month_filename}")
if not ids:
  print(f"Waiting for {month_filename} in Drive")
else:
  month_json = download_json_from_gdrive(next(iter(ids)), f"งวด {period}")
  rows = month_json.get("tables", {}).get("SERIES")
  if (
      month_json.get("meta", {}).get("period") != period
      or not isinstance(rows, list)
      or not rows
      or any(
          not row.get("bucket_start", "").startswith(f"{period}-")
          or row.get("grain") not in {"15min", "hour", "day"}
          for row in rows
      )
  ):
    raise ValueError(
        f"Expected {month_filename} "
        f"with meta.period={period} and only that month's detail rows"
    )
  with open(month_filename, "w", encoding="utf-8") as f:
    json.dump(month_json, f, ensure_ascii=False, indent=2)
  print(f"อัปเดตไฟล์ {month_filename} สำเร็จเรียบร้อย")
  
# 3. ดึง summary.json จาก Google Drive มาทับทั้งไฟล์ (ถ้ามีการตั้งค่า GDRIVE_SUMMARY_FILE_ID)
if summary_file_id:
  summary_json = download_json_from_gdrive(summary_file_id, "summary.json")
  with open("summary.json", "w", encoding="utf-8") as f:
    json.dump(summary_json, f, ensure_ascii=False, indent=2)
  print("เขียนทับไฟล์ summary.json ทั้งไฟล์สำเร็จเรียบร้อย")
else:
  print("ไม่ได้ตั้งค่า GDRIVE_SUMMARY_FILE_ID ข้ามการทับไฟล์ summary.json")
