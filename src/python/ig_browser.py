#!/usr/bin/env python3
"""ig_browser.py — ambil video Instagram lewat browser sungguhan + cookie sesi.

Dipakai downloader.py sebagai jalur terakhir untuk Instagram. Permintaan HTTP
biasa ditolak (400/401/"empty media response") walau cookie benar, karena IG
meminta konteks browser. Chromium memutar reel dengan sesi yang sama, lalu URL
segmen CDN dibaca dari lalu lintas jaringan:
  /m78/  = audio AAC
  lainnya (m367 dst) = video
Keduanya digabung dengan ffmpeg -c copy.

Pemakaian: ig_browser.py <url> <outdir>
Output stdout: JSON {"ok":true,...} atau {"ok":false,"error":"..."}
Dijalankan oleh penerjemah yang punya modul playwright (lihat WA_PY_BROWSER).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import uuid
from datetime import datetime

MAX_BYTES = 50 * 1024 * 1024
WATCH_SEC = 10000          # milidetik menonton jaringan setelah halaman dibuka
MAX_TRIES = 8              # kandidat video yang dicoba

CHROME_CANDIDATES = (
    '/home/agentuser/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    '/usr/bin/google-chrome',
)

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
PROFILE_DIR = os.path.expanduser('~/wa-data/ig-profile')
VIDEO_URL_RE = re.compile(r'instagram\.com/(reel|reels|tv)/', re.I)


def fail(msg):
    print(json.dumps({"ok": False, "error": msg}))
    sys.exit(0)


def find_chrome():
    for c in CHROME_CANDIDATES:
        if os.path.exists(c):
            return c
    return shutil.which('chromium') or shutil.which('google-chrome')


def cookies_path():
    env = os.environ.get('WA_IG_COOKIES', '').strip()
    for p in (env, os.path.expanduser('~/wa-data/ig-cookies.txt')):
        if p and os.path.exists(p):
            return p
    return None


def load_cookies():
    """List cookie untuk Playwright. Terima JSON (Cookie-Editor) atau Netscape."""
    path = cookies_path()
    if not path:
        return []
    with open(path, encoding='utf-8', errors='replace') as f:
        text = f.read()
    out = []
    if text.lstrip()[:1] in ('[', '{'):
        data = json.loads(text)
        items = data if isinstance(data, list) else data.get('cookies', [])
        for it in items:
            if isinstance(it, dict) and it.get('name'):
                out.append({'name': it['name'], 'value': str(it.get('value', '')),
                            'domain': it.get('domain') or '.instagram.com',
                            'path': it.get('path') or '/',
                            'secure': bool(it.get('secure', True)),
                            'httpOnly': bool(it.get('httpOnly', False))})
    else:
        for line in text.splitlines():
            if not line.strip() or line.startswith('#'):
                continue
            p = line.split('\t')
            if len(p) >= 7 and p[5]:
                out.append({'name': p[5], 'value': p[6], 'domain': p[0] or '.instagram.com',
                            'path': p[2] or '/', 'secure': p[3].upper() == 'TRUE',
                            'httpOnly': False})
    if not any(c['name'] == 'sessionid' for c in out):
        return []
    return out


def base_url(u):
    return re.sub(r'&byte(start|end|range)=[^&]*', '', u)


def grab(url):
    """Buka halaman dengan profil tetap. Kembalikan dict info halaman."""
    from playwright.sync_api import sync_playwright
    exe = find_chrome()
    if not exe:
        fail('CHROME_MISSING')
    os.makedirs(PROFILE_DIR, mode=0o700, exist_ok=True)
    seen = []
    og = title = ''
    walled = False
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            PROFILE_DIR, executable_path=exe, headless=True,
            viewport={'width': 1080, 'height': 1920}, device_scale_factor=2,
            user_agent=UA, args=['--no-sandbox', '--disable-dev-shm-usage'])
        try:
            # Profil tetap menyimpan sesi. Bila belum ada sessionid, suntik dari berkas.
            names = {c.get('name') for c in ctx.cookies()}
            if 'sessionid' not in names:
                ctx.add_cookies(load_cookies())
            # Kurangi jejak otomasi: IG mencabut sesi bila melihat navigator.webdriver.
            try:
                ctx.add_init_script(
                    "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"
                    "Object.defineProperty(navigator,'languages',{get:()=>['id-ID','en-US']});")
            except Exception:
                pass
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.on('request', lambda r: seen.append(r.url) if '.mp4' in r.url else None)
            page.goto(url, wait_until='domcontentloaded', timeout=45000)
            page.wait_for_timeout(WATCH_SEC)
            try:
                st = page.evaluate(
                    "() => {const m=document.querySelector('meta[property=\"og:image\"]');"
                    "const b=document.body.innerText||'';"
                    "return {og: m ? m.content : '', title: document.title||'',"
                    "wall: b.includes('Log in') || b.includes('Masuk'),"
                    "vids: document.querySelectorAll('video').length}}")
                og = st.get('og') or ''
                title = (st.get('title') or '').split('\u2022')[0].split('|')[0].strip()
                walled = bool(st.get('wall')) and not st.get('vids')
            except Exception:
                pass
        finally:
            ctx.close()
    uniq = []
    for u in seen:
        b2 = base_url(u)
        if b2 not in uniq:
            uniq.append(b2)
    return {'segments': uniq, 'og': og, 'title': title, 'walled': walled}


def fetch(u, path):
    req = urllib.request.Request(u, headers={'User-Agent': UA,
                                             'Referer': 'https://www.instagram.com/'})
    with urllib.request.urlopen(req, timeout=90) as r, open(path, 'wb') as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            if f.tell() > MAX_BYTES:
                return None
    return path


def probe(path):
    """(lebar, tinggi, durasi, ada_audio) atau None."""
    try:
        out = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries',
             'stream=codec_type,width,height:format=duration', '-of', 'json', path],
            capture_output=True, text=True, timeout=25).stdout
        d = json.loads(out)
    except Exception:
        return None
    w = h = 0
    audio = False
    for s in d.get('streams') or []:
        if s.get('codec_type') == 'video':
            w = max(w, int(s.get('width') or 0))
            h = max(h, int(s.get('height') or 0))
        elif s.get('codec_type') == 'audio':
            audio = True
    try:
        dur = float((d.get('format') or {}).get('duration') or 0)
    except Exception:
        dur = 0.0
    return w, h, dur, audio


def main():
    if len(sys.argv) < 3:
        fail('pemakaian: ig_browser.py <url> <outdir>')
    url, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    if not load_cookies():
        fail('COOKIES_MISSING')

    try:
        info = grab(url)
    except Exception as e:
        fail('BROWSER_GAGAL:' + type(e).__name__)
    urls = info['segments']
    if not urls and info.get('walled'):
        # Login wall / sesi dicabut IG. Jangan pernah kirim gambar halaman login.
        fail('SESSION_DEAD')
    if not urls:
        # Bukan video: postingan foto. og:image adalah gambar resolusi penuh.
        # Reel/tv tidak boleh jatuh ke gambar sampul.
        if VIDEO_URL_RE.search(url):
            fail('VIDEO_BLOCKED')
        og = info.get('og') or ''
        if og.startswith('http'):
            tmp0 = tempfile.mkdtemp(prefix='igimg-', dir='/dev/shm')
            try:
                p = os.path.join(tmp0, 'i.jpg')
                if fetch(og, p) and os.path.getsize(p) > 5 * 1024:
                    out = os.path.join(outdir,
                                       f'dl-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}.jpg')
                    shutil.copyfile(p, out)
                    print(json.dumps({"ok": True, "kind": "image", "path": out,
                                      "title": info.get('title') or None,
                                      "size": os.path.getsize(out)}))
                    return
            except Exception:
                pass
            finally:
                shutil.rmtree(tmp0, ignore_errors=True)
        fail('NO_STREAM')

    tmp = tempfile.mkdtemp(prefix='igseg-', dir='/dev/shm')
    try:
        vids = [u for u in urls if '/m78/' not in u]
        auds = [u for u in urls if '/m78/' in u]
        best = None  # (piksel, path, durasi)
        for i, u in enumerate(vids[:MAX_TRIES]):
            p = os.path.join(tmp, f'v{i}.mp4')
            try:
                if not fetch(u, p):
                    continue
            except Exception:
                continue
            info = probe(p)
            if not info:
                continue
            w, h, dur, has_audio = info
            if w == 0:
                continue
            if best is None or w * h > best[0]:
                best = (w * h, p, dur, has_audio)
        if not best:
            fail('VIDEO_SEGMENT_GAGAL')

        pix, vpath, vdur, vhas_audio = best
        final = os.path.join(outdir, f'dl-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}.mp4')
        if vhas_audio:
            os.replace(vpath, final)
        else:
            apath = None
            for i, u in enumerate(auds[:MAX_TRIES]):
                p = os.path.join(tmp, f'a{i}.mp4')
                try:
                    if not fetch(u, p):
                        continue
                except Exception:
                    continue
                info = probe(p)
                if not info:
                    continue
                adur = info[2]
                if vdur and abs(adur - vdur) > 1.5:
                    continue
                apath = p
                break
            if apath:
                r = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error',
                                    '-i', vpath, '-i', apath, '-c', 'copy', '-shortest', final],
                                   capture_output=True, text=True, timeout=90)
                if r.returncode != 0 or not os.path.exists(final):
                    shutil.copyfile(vpath, final)
            else:
                shutil.copyfile(vpath, final)

        size = os.path.getsize(final)
        if size < 10 * 1024:
            os.remove(final)
            fail('TOO_SMALL')
        if size > MAX_BYTES:
            os.remove(final)
            fail('TOO_LARGE')
        print(json.dumps({"ok": True, "kind": "video", "path": final,
                          "title": info.get('title') or None, "size": size}))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
