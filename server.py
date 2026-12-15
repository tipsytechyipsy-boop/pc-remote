"""
PC Remote - control your Windows PC from your iPhone.

Run:  python server.py
Then open the URL it prints on your iPhone (best through Tailscale, see README).
Every /api call needs the secret token from config.json.
"""
import ctypes
import sys
import io
import json
import os
import platform
import secrets
import shutil
import socket
import subprocess
import time
import uuid
from functools import lru_cache
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory, send_file, Response, abort, redirect
import psutil

try:
    from PIL import Image, ImageGrab, ImageOps
except Exception:  # Pillow is optional - screen peek and photo thumbnails need it
    Image = ImageGrab = ImageOps = None

try:
    from send2trash import send2trash  # deletes go to the Recycle Bin
except Exception:
    send2trash = None

BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
CFG_PATH = BASE / "config.json"
IS_WIN = platform.system() == "Windows"


# ---------------------------------------------------------------- config
def load_cfg():
    if not CFG_PATH.exists():  # first run: start from the template (config.json is never uploaded)
        shutil.copy(BASE / "config.example.json", CFG_PATH)
    cfg = json.loads(CFG_PATH.read_text(encoding="utf-8"))
    if not cfg.get("token") or cfg["token"] == "CHANGE_ME":
        cfg["token"] = secrets.token_urlsafe(24)
        CFG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg


CFG = load_cfg()
app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = int(CFG.get("max_upload_gb", 8) * 1024**3)


@app.before_request
def guard():
    if request.path.startswith("/api/"):
        # Header for normal calls; cookie so photos, videos and downloads work too
        given = request.headers.get("X-Token") or request.cookies.get("tok", "")
        if not secrets.compare_digest(given, CFG["token"]):
            return jsonify(error="Wrong or missing token"), 401


# ---------------------------------------------------------------- helpers
VK = {  # Windows virtual-key codes for media keys
    "mute": 0xAD, "voldown": 0xAE, "volup": 0xAF,
    "next": 0xB0, "prev": 0xB1, "playpause": 0xB3,
}


def press_key(vk):
    u = ctypes.windll.user32
    u.keybd_event(vk, 0, 0, 0)
    u.keybd_event(vk, 0, 2, 0)


def running(names):
    names = {n.lower() for n in names}
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info["name"] or "").lower() in names:
                return True
        except Exception:
            pass
    return False


def gpu_stats():
    if not shutil.which("nvidia-smi"):
        return None
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip().splitlines()[0]
        util, temp = [x.strip() for x in out.split(",")]
        return {"util": int(util), "temp": int(temp)}
    except Exception:
        return None


def run_hidden(args):
    subprocess.Popen(args, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


# ---------------------------------------------------------------- API
@app.get("/api/status")
def status():
    bat = psutil.sensors_battery()
    vm = psutil.virtual_memory()
    return jsonify(
        host=socket.gethostname(),
        cpu=psutil.cpu_percent(interval=0.3),
        ram=vm.percent,
        ram_used_gb=round(vm.used / 1e9, 1),
        ram_total_gb=round(vm.total / 1e9, 1),
        gpu=gpu_stats(),
        battery=None if not bat else {"percent": round(bat.percent), "plugged": bat.power_plugged},
        uptime_s=int(time.time() - psutil.boot_time()),
        sunshine=running(["sunshine.exe"]),
        wake_url=CFG.get("esp32_wake_url", ""),
    )


@app.post("/api/power")
def power():
    action = (request.json or {}).get("action")
    delay = str(int(CFG.get("shutdown_delay_seconds", 30)))
    if not IS_WIN:
        return jsonify(error="Power actions only work on Windows"), 400
    if action == "lock":
        ctypes.windll.user32.LockWorkStation()
    elif action == "sleep":
        # Sleeps (or hibernates if hibernation is on - see README)
        ctypes.windll.powrprof.SetSuspendState(False, True, False)
    elif action == "hibernate":
        run_hidden(["shutdown", "/h"])
    elif action == "restart":
        run_hidden(["shutdown", "/r", "/t", delay])
    elif action == "shutdown":
        run_hidden(["shutdown", "/s", "/t", delay])
    elif action == "cancel":
        run_hidden(["shutdown", "/a"])
    elif action == "monitor_off":
        ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)
    else:
        return jsonify(error="Unknown action"), 400
    return jsonify(ok=True, action=action, delay=delay)


@app.post("/api/media")
def media():
    key = (request.json or {}).get("key")
    if key not in VK:
        return jsonify(error="Unknown key"), 400
    if IS_WIN:
        press_key(VK[key])
    return jsonify(ok=True)


@app.get("/api/apps")
def apps():
    return jsonify(apps=list(CFG.get("apps", {}).keys()))


@app.post("/api/launch")
def launch():
    name = (request.json or {}).get("app")
    target = CFG.get("apps", {}).get(name)
    if not target:  # only apps listed in config.json can be opened
        return jsonify(error="App not in config.json"), 400
    os.startfile(target)
    return jsonify(ok=True)


@app.post("/api/claude/remote")
def claude_remote():
    """Opens a terminal running `claude --remote-control` so you can drive
    Claude Code (and approve its prompts) from the Code tab of the Claude app."""
    c = CFG.get("claude", {})
    folder = os.path.expandvars(os.path.expanduser(c.get("project_folder") or "~"))
    if not Path(folder).is_dir():
        return jsonify(error=f"Folder not found: {folder}"), 400
    if not shutil.which("claude"):
        return jsonify(error="Claude Code CLI not found on PATH"), 400
    args = ["cmd", "/k", "claude", "--remote-control"]
    if c.get("session_name"):
        args.append(c["session_name"])
    subprocess.Popen(args, cwd=folder,
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    return jsonify(ok=True)


@app.get("/api/screenshot")
def screenshot():
    if ImageGrab is None:
        return jsonify(error="Install Pillow for screen peek"), 400
    img = ImageGrab.grab(all_screens=False)
    img.thumbnail((1400, 1400))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=70)
    return Response(buf.getvalue(), mimetype="image/jpeg",
                    headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------- cloud storage
def storage_roots():
    roots = {}
    for name, p in CFG.get("storage", {}).items():
        path = Path(os.path.expandvars(os.path.expanduser(p)))
        if CFG.get("create_missing_folders", True) and not path.exists() and path.parent.exists():
            try:
                path.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
        if path.is_dir():
            roots[name] = path.resolve()
    return roots


def safe_path(root, rel=""):
    """Resolve root + rel and refuse anything outside the shared folder."""
    roots = storage_roots()
    if root not in roots:
        abort(404, "Unknown folder")
    base = roots[root]
    p = (base / (rel or "")).resolve()
    if p != base and base not in p.parents:
        abort(400, "Path outside shared folder")
    return base, p


BAD = set('<>:"/\\|?*')


def clean_name(name):
    name = "".join(c for c in (name or "") if c not in BAD and ord(c) >= 32).strip().rstrip(". ")
    if not name or name in (".", ".."):
        abort(400, "Bad name")
    return name[:200]


def unique(path: Path):
    if not path.exists():
        return path
    stem, suf, i = path.stem, path.suffix, 1
    while (path.parent / f"{stem} ({i}){suf}").exists():
        i += 1
    return path.parent / f"{stem} ({i}){suf}"


def is_hidden(p: Path):
    if p.name.startswith(".") or p.name.lower() in ("desktop.ini", "thumbs.db", "$recycle.bin", "system volume information"):
        return True
    try:
        return bool(IS_WIN and os.stat(p).st_file_attributes & 0x2)  # FILE_ATTRIBUTE_HIDDEN
    except Exception:
        return False


@app.errorhandler(400)
@app.errorhandler(404)
@app.errorhandler(413)
def err(e):
    if request.path.startswith("/api/"):
        msg = "File too big" if getattr(e, "code", 0) == 413 else getattr(e, "description", str(e))
        return jsonify(error=msg), getattr(e, "code", 400)
    return e


@app.get("/api/files/roots")
def files_roots():
    out = []
    for name, path in storage_roots().items():
        try:
            du = shutil.disk_usage(path)
            out.append(dict(name=name, path=str(path), total=du.total, free=du.free))
        except Exception:
            out.append(dict(name=name, path=str(path)))
    return jsonify(roots=out, upload_root=CFG.get("default_upload_folder"))


@app.get("/api/files/list")
def files_list():
    base, p = safe_path(request.args.get("root"), request.args.get("path", ""))
    if not p.is_dir():
        abort(404, "Folder not found")
    items = []
    try:
        entries = list(os.scandir(p))
    except PermissionError:
        abort(400, "Windows won't let me open this folder")
    for e in entries:
        ep = Path(e.path)
        if is_hidden(ep):
            continue
        try:
            st = e.stat()
            items.append(dict(name=e.name, dir=e.is_dir(), size=0 if e.is_dir() else st.st_size, mtime=int(st.st_mtime)))
        except Exception:
            continue
    items.sort(key=lambda x: (not x["dir"], x["name"].lower()))
    rel = p.relative_to(base).as_posix()
    return jsonify(path="" if rel == "." else rel, items=items)


@app.get("/api/files/get")
def files_get():
    _, p = safe_path(request.args.get("root"), request.args.get("path", ""))
    if not p.is_file():
        abort(404, "File not found")
    # conditional=True gives range requests, so videos can be scrubbed on the phone
    return send_file(p, as_attachment=request.args.get("dl") == "1",
                     download_name=p.name, conditional=True, max_age=0)


@lru_cache(maxsize=512)
def _thumb(path_str, mtime, size):
    with Image.open(path_str) as im:
        im = ImageOps.exif_transpose(im)
        im.thumbnail((size, size))
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "JPEG", quality=72)
        return buf.getvalue()


@app.get("/api/files/thumb")
def files_thumb():
    _, p = safe_path(request.args.get("root"), request.args.get("path", ""))
    if Image is None or not p.is_file():
        abort(404, "No thumbnail")
    try:
        data = _thumb(str(p), p.stat().st_mtime, 320)
    except Exception:
        abort(404, "No thumbnail")
    return Response(data, mimetype="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


@app.post("/api/files/upload")
def files_upload():
    _, folder = safe_path(request.args.get("root"), request.args.get("path", ""))
    if not folder.is_dir():
        abort(404, "Folder not found")
    saved = []
    for f in request.files.getlist("files"):
        dest = unique(folder / clean_name(Path(f.filename or "upload").name))
        tmp = dest.with_name(f".{uuid.uuid4().hex}.part")
        f.save(tmp)           # write to a temp name first so half-uploads never look finished
        tmp.replace(dest)
        saved.append(dest.name)
    return jsonify(ok=True, saved=saved)


@app.post("/api/files/mkdir")
def files_mkdir():
    d = request.json or {}
    _, folder = safe_path(d.get("root"), d.get("path", ""))
    new = unique(folder / clean_name(d.get("name")))
    new.mkdir()
    return jsonify(ok=True, name=new.name)


@app.post("/api/files/rename")
def files_rename():
    d = request.json or {}
    base, p = safe_path(d.get("root"), d.get("path", ""))
    if p == base:
        abort(400, "Can't rename a shared folder")
    new = p.parent / clean_name(d.get("name"))
    if new.exists():
        abort(400, "Something with that name already exists")
    p.rename(new)
    return jsonify(ok=True)


@app.post("/api/files/delete")
def files_delete():
    d = request.json or {}
    base, p = safe_path(d.get("root"), d.get("path", ""))
    if p == base or not p.exists():
        abort(400, "Can't delete that")
    if send2trash is None:
        abort(400, "Install send2trash so deletes go to the Recycle Bin")
    send2trash(str(p))
    return jsonify(ok=True)


# ---------------------------------------------------------------- clipboard
@app.get("/api/clipboard")
def clip_get():
    if not IS_WIN:
        return jsonify(text="")
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"],
        capture_output=True, timeout=8,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return jsonify(text=out.stdout.decode("utf-8", "replace").rstrip("\r\n"))


@app.post("/api/clipboard")
def clip_set():
    text = (request.json or {}).get("text", "")
    if IS_WIN:
        subprocess.run(["clip"], input=text.encode("utf-16"), timeout=8,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return jsonify(ok=True)


# ---------------------------------------------------------------- web app
@app.post("/share")
def share_fallback():
    # Android shares are normally caught by the app's service worker; this only
    # runs if it wasn't installed yet, so just open the app.
    return redirect("/?tab=files", 303)


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.get("/<path:name>")
def static_files(name):
    return send_from_directory(STATIC, name)


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def tailscale_url():
    """https://<pc>.<tailnet>.ts.net if Tailscale is installed and logged in."""
    exe = shutil.which("tailscale") or r"C:\Program Files\Tailscale\tailscale.exe"
    try:
        out = subprocess.run([exe, "status", "--json"], capture_output=True, text=True, timeout=5,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        name = (json.loads(out).get("Self", {}).get("DNSName") or "").rstrip(".")
        return f"https://{name}" if name else None
    except Exception:
        return None


def write_setup_files(port, ascii_qr=True):
    """SETUP-LINK.txt + setup-qr.png: scan once on a phone and the app is connected."""
    ts = tailscale_url()
    lan = f"http://{lan_ip()}:{port}"
    main = ts or lan
    link = f"{main}/#token={CFG['token']}"
    lines = [
        "PC Remote - setup link (keep this private, it unlocks your PC!)",
        "",
        f"Open on your phone:  {link}",
        f"Home Wi-Fi only:     {lan}/#token={CFG['token']}",
        f"Token:               {CFG['token']}",
        "",
        "Tailscale: " + (f"found ({ts}). Run once:  tailscale serve --bg {port}" if ts
                         else "not found - install it from tailscale.com to use the app outside home."),
    ]
    (BASE / "SETUP-LINK.txt").write_text("\n".join(lines), encoding="utf-8")
    try:
        import qrcode
        qr = qrcode.QRCode(border=2, box_size=12)
        qr.add_data(link)
        qr.make_image(fill_color="black", back_color="white").save(BASE / "setup-qr.png")
        if sys.stdout and ascii_qr:
            try:
                sys.stdout.reconfigure(encoding="utf-8")
                qr.print_ascii(invert=True)
            except Exception:
                pass
    except Exception:
        pass
    return link, lines


if __name__ == "__main__":
    port = int(CFG.get("port", 8765))
    setup_only = "--setup-only" in sys.argv
    link, lines = write_setup_files(port, ascii_qr=not setup_only)
    if setup_only:  # used by setup.ps1: just refresh SETUP-LINK.txt / setup-qr.png
        print("  " + "\n  ".join(lines[2:]))
        sys.exit(0)
    if sys.stdout:  # pythonw (background start) has no console
        print("\n  PC Remote is running\n")
        print("  " + "\n  ".join(lines[2:]))
        print("\n  Scan the QR code above (or open setup-qr.png) with your phone camera.\n")
    if "--open-qr" in sys.argv and IS_WIN and (BASE / "setup-qr.png").exists():
        os.startfile(BASE / "setup-qr.png")
    try:
        from waitress import serve  # sturdier than Flask's dev server for big uploads
        serve(app, host="0.0.0.0", port=port, threads=12,
              max_request_body_size=app.config["MAX_CONTENT_LENGTH"], channel_timeout=600)
    except ImportError:
        app.run(host="0.0.0.0", port=port, threaded=True)
