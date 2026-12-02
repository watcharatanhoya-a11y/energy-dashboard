from datetime import datetime, timedelta, timezone
import json
import os
import urllib.request


def download_json_from_gdrive(file_id: str, label: str):
  url = f"https://drive.google.com/uc?export=download&id={file_id}"
  print(f"กำลังดึงข้อมูล {label} จาก Google Drive...")
  req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
  with urllib.request.urlopen(req) as response:
    raw_content = response.read().decode("utf-8")

  try:
    return json.loads(raw_content)
  except json.JSONDecodeError:
    raise ValueError(
        f"ไม่สามารถแปลงข้อมูล {label} เป็น JSON ได้"
        " กรุณาตรวจสอบว่าแชร์ไฟล์เป็นสาธารณะและรูปแบบถูกต้องแล้ว"
    )


file_id = os.environ.get("GDRIVE_FILE_ID")
if not file_id:
  raise ValueError("ไม่พบค่า GDRIVE_FILE_ID ใน GitHub Secrets")

summary_file_id = os.environ.get("GDRIVE_SUMMARY_FILE_ID", "").strip()

bkk_tz = timezone(timedelta(hours=7))
now_bkk = datetime.now(bkk_tz)
period = now_bkk.strftime("%Y-%m")
month_filename = f"data-{period}.json"

# 1. ดึงและบันทึกไฟล์รายเดือนปัจจุบัน data-YYYY-MM.json
month_json = download_json_from_gdrive(file_id, f"งวด {period}")
with open(month_filename, "w", encoding="utf-8") as f:
  json.dump(month_json, f, ensure_ascii=False, indent=2)
print(f"อัปเดตไฟล์ {month_filename} สำเร็จเรียบร้อย")

# 2. ตรวจสอบและอัปเดต index.json ให้ตรงโครงสร้าง months
index_filename = "index.json"
if os.path.exists(index_filename):
  with open(index_filename, "r", encoding="utf-8") as f:
    index_data = json.load(f)
else:
  index_data = {"schema_version": "holt-months/v1", "months": {}}

months_map = index_data.get("months")
if not isinstance(months_map, dict):
  months_map = {}

months_map[period] = month_filename
index_data["months"] = dict(sorted(months_map.items()))
if "schema_version" not in index_data:
  index_data["schema_version"] = "holt-months/v1"

with open(index_filename, "w", encoding="utf-8") as f:
  json.dump(index_data, f, ensure_ascii=False, indent=2)
print(f"ตรวจสอบ {index_filename} สำหรับ {period} เรียบร้อย")

# 3. ดึง summary.json จาก Google Drive มาทับทั้งไฟล์ (ถ้ามีการตั้งค่า GDRIVE_SUMMARY_FILE_ID)
if summary_file_id:
  summary_json = download_json_from_gdrive(summary_file_id, "summary.json")
  with open("summary.json", "w", encoding="utf-8") as f:
    json.dump(summary_json, f, ensure_ascii=False, indent=2)
  print("เขียนทับไฟล์ summary.json ทั้งไฟล์สำเร็จเรียบร้อย")
else:
  print("ไม่ได้ตั้งค่า GDRIVE_SUMMARY_FILE_ID ข้ามการทับไฟล์ summary.json")
