# ตัวโหลดวิดีโอออฟไลน์ (Windows)
1. ติดตั้ง Python 3.10+ (ติ๊ก "Add to PATH") และ ffmpeg (`winget install Gyan.FFmpeg`)
2. ดับเบิลคลิก `run.bat` เบราว์เซอร์จะเปิดที่ http://127.0.0.1:5000
3. วางลิงก์ เลือกคุณภาพ กดดาวน์โหลด ไฟล์จะอยู่ในโฟลเดอร์ `downloads`

ใช้กับเนื้อหาที่คุณมีสิทธิ์โหลดเท่านั้น ไม่รองรับ DRM
อัปเดต yt-dlp เป็นระยะ: `pip install -U yt-dlp`

## ทำเป็นโปรแกรม .exe
ดับเบิลคลิก `build.bat` จะได้ `dist\VideoDownloader.exe` ดับเบิลคลิกเพื่อเปิด
จะเปิดเป็นหน้าต่างโปรแกรม (ต้องมี Microsoft Edge WebView2 ซึ่ง Windows 10/11 ส่วนใหญ่มีอยู่แล้ว) ไฟล์ที่โหลดอยู่ในโฟลเดอร์ `downloads` ข้างไฟล์ exe
ต้องมี ffmpeg.exe และ ffprobe.exe อยู่ข้างไฟล์ exe หรืออยู่ใน PATH
