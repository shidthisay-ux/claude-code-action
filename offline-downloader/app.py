"""เว็บแอปดาวน์โหลดวิดีโอเพื่อดูออฟไลน์ (ใช้ yt-dlp)
ใช้กับเนื้อหาที่คุณมีสิทธิ์ดาวน์โหลดเท่านั้น และไม่รองรับสตรีมที่มี DRM
"""
import os, queue, subprocess, sys, threading, uuid, webbrowser
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory, render_template_string
import yt_dlp

BASE_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
DOWNLOAD_DIR = BASE_DIR / "downloads"
os.environ["PATH"] = str(BASE_DIR) + os.pathsep + os.environ.get("PATH", "")  # ใช้ ffmpeg ที่วางข้าง exe
DOWNLOAD_DIR.mkdir(exist_ok=True)
app = Flask(__name__)
jobs = {}
q = queue.Queue()
WORKERS = int(os.environ.get("WORKERS", "2"))  # จำนวนวิดีโอที่โหลดพร้อมกัน

def new_job(url, quality, subs, up, kind="video"):
    jid = uuid.uuid4().hex[:8]
    jobs[jid] = dict(id=jid, url=url, title=None, status="รอคิว", percent=0.0,
                     speed="", file=None, error=None)
    q.put((jid, kind, url, quality, subs, up))
    return jid

def expand(job_id, url, quality, subs, up):
    job = jobs[job_id]
    job["status"] = "กำลังอ่านเพลย์ลิสต์"
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": "in_playlist", "noplaylist": False}) as ydl:
            info = ydl.extract_info(url, download=False)
        entries = [e for e in (info.get("entries") or []) if e]
        if not entries:  # ไม่ใช่เพลย์ลิสต์ โหลดเป็นวิดีโอเดี่ยว
            job["status"] = "รอคิว"
            q.put((job_id, "video", url, quality, subs, up))
            return
        job["title"] = "เพลย์ลิสต์: " + str(info.get("title") or url)
        n = 0
        for e in entries:
            u = e.get("webpage_url") or e.get("url")
            if u and u.startswith("http"):
                new_job(u, quality, subs, up); n += 1
        job.update(status=f"เพิ่มเข้าคิว {n} รายการ", percent=100)
    except Exception as e:
        job.update(status="ล้มเหลว", error=str(e)[:300])

def worker():
    while True:
        jid, kind, url, quality, subs, up = q.get()
        try:
            (expand if kind == "expand" else run)(jid, url, quality, subs, up)
        finally:
            q.task_done()

for _ in range(WORKERS):
    threading.Thread(target=worker, daemon=True).start()

PAGE = """<!doctype html><html lang="th"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ตัวโหลดวิดีโอออฟไลน์</title>
<style>
body{font-family:Tahoma,sans-serif;max-width:760px;margin:2rem auto;padding:0 1rem;background:#111;color:#eee}
textarea,input,select,button{font-size:1rem;padding:.6rem;border-radius:6px;border:1px solid #444;background:#222;color:#eee}
textarea,input[type=text]{width:100%;box-sizing:border-box;margin-bottom:.5rem}
textarea{width:100%;box-sizing:border-box;margin-bottom:.5rem}
button{background:#2563eb;border:0;cursor:pointer}
.job{background:#1c1c1c;padding:.8rem;margin-top:.8rem;border-radius:8px}
.bar{height:8px;background:#333;border-radius:4px;overflow:hidden;margin:.4rem 0}
.bar div{height:100%;background:#22c55e;width:0}
small{color:#999}a{color:#60a5fa}
</style>
<h1>ตัวโหลดวิดีโอออฟไลน์</h1>
<small>ใช้กับเนื้อหาที่คุณมีสิทธิ์โหลดเท่านั้น ไม่รองรับสตรีมที่มี DRM</small>
<form id="f"><br>
<textarea id="url" rows="5" placeholder="วางลิงก์ได้หลายบรรทัด (1 บรรทัดต่อ 1 ลิงก์) หรือลิงก์เพลย์ลิสต์" required></textarea>
<select id="q"><option value="best">คุณภาพสูงสุด</option><option value="2160">4K (2160p)</option><option value="1440">1440p</option><option value="1080">1080p</option>
<option value="720">720p</option><option value="480">480p</option></select>
<select id="up"><option value="0">ไม่ปรับขนาด</option><option value="1080">ปรับให้เป็น HD (1080p)</option><option value="2160">ปรับให้เป็น 4K</option></select>
<label><input type="checkbox" id="subs" style="width:auto"> ซับไตเติล</label>
<label><input type="checkbox" id="pl" style="width:auto" checked> โหลดทั้งเพลย์ลิสต์</label>
<button>ดาวน์โหลด</button></form>
<div id="jobs"></div>
<script>
const $=id=>document.getElementById(id);
$('f').onsubmit=async e=>{e.preventDefault();
 await fetch('/api/download',{method:'POST',headers:{'Content-Type':'application/json'},
 body:JSON.stringify({urls:$('url').value,playlist:$('pl').checked,quality:$('q').value,subs:$('subs').checked,upscale:$('up').value})});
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
    jobs[job_id]["status"] = "เริ่มโหลด"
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
    raw = d.get("urls") or d.get("url") or ""
    lines = raw.splitlines() if isinstance(raw, str) else raw
    urls = list(dict.fromkeys(l.strip() for l in lines if l.strip().startswith(("http://", "https://"))))
    if not urls:
        return jsonify(error="ไม่พบลิงก์ที่ถูกต้อง"), 400
    quality, subs = d.get("quality", "best"), bool(d.get("subs"))
    up = int(d.get("upscale") or 0)
    kind = "expand" if d.get("playlist") else "video"
    ids = [new_job(u, quality, subs, up, kind) for u in urls]
    return jsonify(ids=ids)

@app.get("/api/jobs")
def list_jobs(): return jsonify(list(jobs.values())[::-1])

@app.get("/files/<path:name>")
def files(name): return send_from_directory(DOWNLOAD_DIR, name, as_attachment=True)

if __name__ == "__main__":
    import socket
    port = 5000
    while port < 5020:  # หาพอร์ตว่าง ถ้าเปิดแอปซ้อน
        with socket.socket() as sk:
            if sk.connect_ex(("127.0.0.1", port)) != 0:
                break
        port += 1
    url = f"http://127.0.0.1:{port}"
    try:
        import webview  # หน้าต่างโปรแกรมของตัวเอง (pywebview)
    except ImportError:
        webview = None
    if webview:
        threading.Thread(target=lambda: app.run(host="127.0.0.1", port=port), daemon=True).start()
        webview.create_window("ตัวโหลดวิดีโอออฟไลน์", url, width=980, height=760, min_size=(600, 500))
        webview.start()  # ปิดหน้าต่างแล้วโปรแกรมจะปิดเอง
    else:  # ไม่มี pywebview: เปิดในเบราว์เซอร์แทน
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
        print(f"เปิดที่ {url}  (ปิดหน้าต่างนี้เพื่อออกจากโปรแกรม)")
        app.run(host="127.0.0.1", port=port)
