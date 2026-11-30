import os
import json
import urllib.request

file_id = os.environ.get("GDRIVE_FILE_ID")
if not file_id:
    raise ValueError("ไม่พบค่า GDRIVE_FILE_ID ใน GitHub Secrets")

download_url = f"https://drive.google.com/uc?export=download&id={file_id}"
output_filename = "data.json"

print("กำลังดึงข้อมูลจาก Google Drive...")
req = urllib.request.Request(download_url, headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req) as response:
    raw_content = response.read().decode('utf-8')

try:
    parsed_json = json.loads(raw_content)
except json.JSONDecodeError:
    raise ValueError("ไม่สามารถแปลงข้อมูลเป็น JSON ได้ กรุณาตรวจสอบว่าแชร์ไฟล์เป็นสาธารณะแล้ว")

with open(output_filename, "w", encoding="utf-8") as f:
    json.dump(parsed_json, f, ensure_ascii=False, indent=2)

print(f"อัปเดตไฟล์ {output_filename} สำเร็จเรียบร้อย")
