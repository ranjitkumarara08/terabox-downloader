"""
TeraBox Player & Downloader - backend (Flask)
Owner use only: resolve PUBLIC TeraBox share links that you own or have
permission to download. Requires your own TeraBox `ndus` cookie in .env

Flow (same public method used by open-source tools):
  1. GET /wap/share/filelist?surl=...        -> extract jsToken
  2. GET /api/shorturlinfo?shorturl=...      -> shareid, uk, sign, timestamp, file list (fs_id, name, size, thumbs)
  3. GET /share/download?...                 -> dlink (direct download link)
"""
import os, re, json, urllib.parse
import requests
from flask import Flask, request, jsonify, render_template, send_from_directory

app = Flask(__name__)
COOKIE = os.environ.get("TERABOX_COOKIE", "")  # e.g. "ndus=xxxxx;"  -- set in .env / hosting secrets, NEVER in code
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36",
    "Cookie": COOKIE,
    "Referer": "https://www.terabox.com/",
}
DOMAINS = ["terabox.com","terabox.app","1024terabox.com","1024tera.com","1024box.com",
           "teraboxshare.com","terafileshare.com","mirrobox.com","nephobox.com","freeterabox.com","tibibox.com"]

def extract_surl(url: str):
    url = (url or "").strip()
    if not any(d in url for d in DOMAINS):
        return None
    m = re.search(r"/s/1?([A-Za-z0-9_-]+)", url)
    return m.group(1) if m else None

def get_js_token(surl):
    r = requests.get("https://www.terabox.com/wap/share/filelist",
                     params={"surl": surl}, headers=HEADERS, timeout=20)
    m = re.search(r'jsToken.*?%28%22(.*?)%22%29|\"jsToken\":\"(.*?)\"', r.text)
    if m:
        return m.group(1) or m.group(2)
    m = re.search(r"fn%28%22(.*?)%22%29", r.text)
    return m.group(1) if m else None

PAGE_HTML = '<!DOCTYPE html>\n<html lang="hi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n<title>TeraBox Player & Downloader Online - Watch Any Video Instantly</title>\n<style>*{box-sizing:border-box}body{margin:0;font-family:system-ui,Arial;background:#0f172a;color:#f1f5f9}header{padding:18px;text-align:center;background:#111827}.wrap{max-width:820px;margin:0 auto;padding:20px}.box{background:#1e293b;border-radius:16px;padding:22px}input{width:100%;padding:14px;border-radius:10px;border:1px solid #475569;background:#0f172a;color:#fff}button{width:100%;margin-top:12px;padding:14px;border:0;border-radius:10px;background:#e91e63;color:#fff;font-size:17px;font-weight:700;cursor:pointer}.card{background:#0f172a;border:1px solid #334155;border-radius:12px;padding:14px;margin-top:14px}video{width:100%;border-radius:10px;background:#000}.dl{display:block;text-align:center;background:#22c55e;color:#fff;padding:12px;border-radius:10px;text-decoration:none;font-weight:700;margin-top:10px}.small{color:#94a3b8;font-size:13px;text-align:center}.telegram{display:block;text-align:center;background:#229ed9;color:#fff;padding:12px;border-radius:10px;text-decoration:none;font-weight:700;margin-top:14px}.ad{border:1px dashed #475569;color:#94a3b8;text-align:center;padding:18px;border-radius:10px;margin:16px 0;font-size:13px}</style></head>\n<body><header><h1>TeraBox Player &amp; Downloader</h1><p>Watch Any Video Instantly - No App, No Login</p></header>\n<div class="wrap"><div class="ad">AD SLOT - yahan apna Adsterra code lagayein</div>\n<div class="box"><input id="url" placeholder="Yahan TeraBox link paste karein - https://terabox.com/s/1xxxx"><button onclick="go()">Watch / Download</button><p id="msg" class="small"></p><div id="out"></div>\n<a class="telegram" href="https://t.me/+l8o8Nh-sKdhmNWU1" target="_blank">Join Our Telegram Channel</a></div>\n<h2>Kaise use karein?</h2><ol><li>TeraBox link copy karein</li><li>Upar paste karke button dabayein</li><li>File dikhega - Watch karein ya Download karein</li></ol>\n<p class="small">Ye tool sirf un public links ke liye hai jinke aap owner hain ya jinhe download karne ki permission hai.</p></div>\n<script>\nlet meta=null;\nasync function go(){const url=document.getElementById(\'url\').value.trim(),msg=document.getElementById(\'msg\'),out=document.getElementById(\'out\');msg.textContent=\'Link check ho raha hai...\';out.innerHTML=\'\';try{const r=await fetch(\'/api/info\',{method:\'POST\',headers:{\'Content-Type\':\'application/json\'},body:JSON.stringify({url})});const j=await r.json();if(!j.ok)throw new Error(j.error);meta=j;msg.textContent=\'\';for(const f of j.files){const mb=f.size?(f.size/1048576).toFixed(1)+\' MB\':\'\';out.innerHTML+=\'<div class="card"><b>\'+(f.name||\'File\')+\'</b><br><span class="small">\'+mb+\'</span><button onclick="dl(\'+f.fs_id+\',this)">Get Download Link</button><div class="play"></div></div>\';}}catch(e){msg.textContent=e.message}}\nasync function dl(fs_id,btn){btn.textContent=\'Link ban raha hai...\';const r=await fetch(\'/api/download\',{method:\'POST\',headers:{\'Content-Type\':\'application/json\'},body:JSON.stringify({uk:meta.uk,shareid:meta.shareid,sign:meta.sign,timestamp:meta.timestamp,fs_id})});const j=await r.json();if(!j.ok){btn.textContent=j.error;return}btn.parentElement.querySelector(\'.play\').innerHTML=\'<video controls src="\'+j.fast_dlink+\'"></video><a class="dl" href="\'+j.fast_dlink+\'">Download Now</a>\';btn.remove();}\n</script></body></html>\n'

@app.route("/")
def home():
    return PAGE_HTML

@app.route("/api/info", methods=["POST"])
def info():
    if not COOKIE:
        return jsonify({"ok": False, "error": "Server par TERABOX_COOKIE set nahi hai. Owner ko apna ndus cookie .env me dalna hoga."}), 500
    data = request.get_json(force=True, silent=True) or {}
    surl = extract_surl(data.get("url", ""))
    if not surl:
        return jsonify({"ok": False, "error": "Invalid TeraBox link. Link me /s/ hona chahiye aur domain supported hona chahiye."}), 400
    try:
        token = get_js_token(surl)
        params = {"app_id": "250528", "web": "1", "channel": "dubox", "clienttype": "0",
                  "jsToken": token, "shorturl": surl, "root": "1"}
        r = requests.get("https://www.terabox.com/api/shorturlinfo", params=params, headers=HEADERS, timeout=20)
        j = r.json()
        if j.get("errno") != 0:
            return jsonify({"ok": False, "error": f"TeraBox error {j.get('errno')}: link expired / cancelled / password-protected ho sakta hai, ya cookie expire ho gaya hai."}), 400
        files = []
        for f in j.get("list", []):
            files.append({
                "fs_id": f.get("fs_id"), "name": f.get("server_filename"),
                "size": f.get("size"), "is_dir": f.get("isdir"),
                "thumb": (f.get("thumbs") or {}).get("url3") or (f.get("thumbs") or {}).get("url2"),
            })
        return jsonify({"ok": True, "shareid": j.get("shareid"), "uk": j.get("uk"),
                        "sign": j.get("sign"), "timestamp": j.get("timestamp"), "files": files})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/api/download", methods=["POST"])
def download():
    data = request.get_json(force=True, silent=True) or {}
    try:
        params = {"app_id": "250528", "web": "1", "channel": "dubox", "clienttype": "0",
                  "uk": data["uk"], "shareid": data["shareid"], "sign": data["sign"],
                  "timestamp": data["timestamp"], "fid_list": json.dumps([data["fs_id"]])}
        r = requests.get("https://www.terabox.com/share/download", params=params, headers=HEADERS, timeout=20)
        j = r.json()
        dlink = (j.get("dlink") or (j.get("list") or [{}])[0].get("dlink"))
        if not dlink:
            return jsonify({"ok": False, "error": "Direct link nahi mila. Cookie expire ya file folder ho sakta hai."}), 400
        # Fast variant used by open-source tools
        fast = dlink.replace("by=themis", "by=dapunta")
        return jsonify({"ok": True, "dlink": dlink, "fast_dlink": fast})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/health")
def health():
    return jsonify({"ok": True, "cookie_set": bool(COOKIE)})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
