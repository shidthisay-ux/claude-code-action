"""เว็บแอปดาวน์โหลดวิดีโอเพื่อดูออฟไลน์ (ใช้ yt-dlp)
ใช้กับเนื้อหาที่คุณมีสิทธิ์ดาวน์โหลดเท่านั้น และไม่รองรับสตรีมที่มี DRM
"""
import subprocess, threading, uuid
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory, render_template_string
import yt_dlp

DOWNLOAD_DIR = Path(__file__).parent / "downloads"
DOWNLOAD_DIR.mkdir(exist_ok=True)
app = Flask(__name__)
jobs = {}

PAGE = """<!doctype html><html lang="th"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ตัวโหลดวิดีโอออฟไลน์</title>
<style>
body{font-family:Tahoma,sans-serif;max-width:760px;margin:2rem auto;padding:0 1rem;background:#111;color:#eee}
input,select,button{font-size:1rem;padding:.6rem;border-radius:6px;border:1px solid #444;background:#222;color:#eee}
input{width:100%;box-sizing:border-box;margin-bottom:.5rem}
button{background:#2563eb;border:0;cursor:pointer}
.job{background:#1c1c1c;padding:.8rem;margin-top:.8rem;border-radius:8px}
.bar{height:8px;background:#333;border-radius:4px;overflow:hidden;margin:.4rem 0}
.bar div{height:100%;background:#22c55e;width:0}
small{color:#999}a{color:#60a5fa}
</style>
<h1>ตัวโหลดวิดีโอออฟไลน์</h1>
<small>ใช้กับเนื้อหาที่คุณมีสิทธิ์โหลดเท่านั้น ไม่รองรับสตรีมที่มี DRM</small>
<form id="f"><br>
<input id="url" placeholder="วางลิงก์วิดีโอหรือ .m3u8 ที่นี่" required>
<select id="q"><option value="best">คุณภาพสูงสุด</option><option value="2160">4K (2160p)</option><option value="1440">1440p</option><option value="1080">1080p</option>
<option value="720">720p</option><option value="480">480p</option></select>
<select id="up"><option value="0">ไม่ปรับขนาด</option><option value="1080">ปรับให้เป็น HD (1080p)</option><option value="2160">ปรับให้เป็น 4K</option></select>
<label><input type="checkbox" id="subs" style="width:auto"> ซับไตเติล</label>
<button>ดาวน์โหลด</button></form>
<div id="jobs"></div>
<script>
const $=id=>document.getElementById(id);
$('f').onsubmit=async e=>{e.preventDefault();
 await fetch('/api/download',{method:'POST',headers:{'Content-Type':'application/json'},
 body:JSON.stringify({url:$('url').value,quality:$('q').value,subs:$('subs').checked,upscale:$('up').value})});
 $('url').value='';};
async function poll(){const r=await (await fetch('/api/jobs')).json();
 $('jobs').innerHTML=r.map(j=>`<div class=job><b>${j.title||j.url}</b>
 <div class=bar><div style="width:${j.percent}%"></div></div>
 <small>${j.status} ${j.percent.toFixed(1)}% ${j.speed||''}</small>
 ${j.file?` · <a href="/files/${encodeURIComponent(j.file)}" download>บันทึกไฟล์</a>`:''}
 ${j.error?`<br><small style="color:#f87171">${j.error}</small>`:''}</div>`).join('');}
setInterval(poll,1000);poll();
</script></html>"""

def video_height(path):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=height", "-of", "csv=p=0", str(path)],
                           capture_output=True, text=True, check=True)
        return int(r.stdout.strip())
    except Exception:
        return 0

def upscale(job, src, target):
    """ขยายภาพด้วย ffmpeg (lanczos + ลด noise + เพิ่มความคมเล็กน้อย)
    หมายเหตุ: ไม่ได้เพิ่มรายละเอียดจริง แค่ทำให้ภาพเนียนและคมขึ้นเมื่อดูบนจอใหญ่"""
    out = src.with_name(src.stem + f" [{target}p]" + src.suffix)
    vf = f"hqdn3d=1.5:1.5:6:6,scale=-2:{target}:flags=lanczos,unsharp=5:5:0.6:5:5:0.0"
    job["status"] = f"กำลังปรับเป็น {target}p"
    subprocess.run(["ffmpeg", "-y", "-i", str(src), "-vf", vf, "-c:v", "libx264",
                    "-preset", "medium", "-crf", "18", "-c:a", "copy", str(out)],
                   check=True, capture_output=True)
    return out

def run(job_id, url, quality, subs, up=0):
    job = jobs[job_id]
    def hook(d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if total:
                job["percent"] = d["downloaded_bytes"] / total * 100
            job["status"] = "กำลังโหลด"
            job["speed"] = (d.get("_speed_str") or "").strip()
        elif d["status"] == "finished":
            job["status"] = "กำลังรวมไฟล์"
    fmt = "bv*+ba/b" if quality == "best" else f"bv*[height<={quality}]+ba/b[height<={quality}]"
    opts = {
        "format": fmt, "outtmpl": str(DOWNLOAD_DIR / "%(title).150B [%(id)s].%(ext)s"),
        "merge_output_format": "mp4", "progress_hooks": [hook], "noplaylist": True,
        "retries": 10, "fragment_retries": 10, "continuedl": True, "quiet": True,
        "allow_unplayable_formats": False,
    }
    if subs:
        opts.update(writesubtitles=True, subtitleslangs=["th", "en"])
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            job["title"] = info.get("title")
            path = Path(ydl.prepare_filename(info)).with_suffix(".mp4")
            h = video_height(path) or info.get("height") or 0
            if up and h and h < up:
                path = upscale(job, path, up)
            job["file"] = path.name
        job.update(status="เสร็จแล้ว", percent=100)
    except Exception as e:
        job.update(status="ล้มเหลว", error=str(e)[:300])

@app.get("/")
def index(): return render_template_string(PAGE)

@app.post("/api/download")
def download():
    d = request.get_json(force=True)
    url = (d.get("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        return jsonify(error="ลิงก์ไม่ถูกต้อง"), 400
    jid = uuid.uuid4().hex[:8]
    jobs[jid] = dict(url=url, title=None, status="รอคิว", percent=0.0, speed="", file=None, error=None)
    threading.Thread(target=run, args=(jid, url, d.get("quality", "best"), bool(d.get("subs")), int(d.get("upscale") or 0)), daemon=True).start()
    return jsonify(id=jid)

@app.get("/api/jobs")
def list_jobs(): return jsonify(list(jobs.values())[::-1])

@app.get("/files/<path:name>")
def files(name): return send_from_directory(DOWNLOAD_DIR, name, as_attachment=True)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
