@echo off
rem สร้างโปรแกรม VideoDownloader.exe (ต้องมี Python และ ffmpeg ในเครื่อง)
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
pip install -q -r requirements.txt pyinstaller
pyinstaller --onefile --noconsole --name VideoDownloader --collect-all yt_dlp app.py
echo.
echo เสร็จแล้ว: dist\VideoDownloader.exe
echo วางไฟล์ ffmpeg.exe และ ffprobe.exe ไว้โฟลเดอร์เดียวกับ exe หรือติดตั้ง ffmpeg ให้อยู่ใน PATH
pause
