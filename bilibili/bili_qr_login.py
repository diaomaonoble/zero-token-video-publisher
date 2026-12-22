import os
# -*- coding: utf-8 -*-
"""
Zero-Token Bilibili Official Web QR Login -> biliup managed account importer.
- Generates a crisp PNG QR code (and optional artifact copy) for 1-scan phone auth.
- Polls Bilibili official passport-login endpoint until confirmed.
- Saves cookies.json strictly in private ~/.config/biliup/ and imports into biliup (--name main --activate).
- NEVER prints SESSDATA, bili_jct, tokens, or secrets to stdout/stderr.
"""
import argparse, http.cookiejar, json, os, shutil, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path
import qrcode

sys.path.insert(0, str(Path(__file__).parent))
from bili_direct import direct_opener_with_cookies

BILIUP_EXE = Path(os.environ.get("BILIUP_EXE", "biliup"))
CONF_DIR = Path(os.environ.get("BILIUP_CONFIG_DIR", str(Path.home() / ".config" / "biliup")))
DEFAULT_COOKIE = CONF_DIR / "cookies.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://passport.bilibili.com/login",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--account", default="main")
    ap.add_argument("--cookie", default=str(DEFAULT_COOKIE))
    ap.add_argument("--qr-out", default=str(CONF_DIR / "bilibili_login_qr.png"))
    ap.add_argument("--qr-copy", default="")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--open", action="store_true")
    args = ap.parse_args()

    CONF_DIR.mkdir(parents=True, exist_ok=True)
    jar = http.cookiejar.CookieJar()
    opener = direct_opener_with_cookies(jar)

    req = urllib.request.Request("https://passport.bilibili.com/x/passport-login/web/qrcode/generate", headers=HEADERS)
    gen = json.loads(opener.open(req, timeout=15).read().decode("utf-8"))
    if gen.get("code") != 0:
        raise RuntimeError(f"QR generate failed: {gen}")

    qr_url = gen["data"]["url"]
    qr_key = gen["data"]["qrcode_key"]

    qr = qrcode.QRCode(version=2, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=4)
    qr.add_data(qr_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    qr_path = Path(args.qr_out)
    img.save(str(qr_path))
    if args.qr_copy:
        Path(args.qr_copy).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(qr_path, args.qr_copy)

    print(f"QR_READY: {qr_path}", flush=True)
    if args.open:
        try:
            os.startfile(str(qr_path))
        except Exception:
            pass

    deadline = time.time() + args.timeout
    last_code = None
    poll_url = f"https://passport.bilibili.com/x/passport-login/web/qrcode/poll?qrcode_key={urllib.parse.quote(qr_key)}"
    while time.time() < deadline:
        time.sleep(2.0)
        preq = urllib.request.Request(poll_url, headers=HEADERS)
        pres = json.loads(opener.open(preq, timeout=15).read().decode("utf-8"))
        d = pres.get("data") or {}
        code = d.get("code")
        if code != last_code:
            last_code = code
            if code == 86101:
                print("[WAIT] Waiting for phone scan...", flush=True)
            elif code == 86090:
                print("[SCANNED] QR scanned! Please tap Confirm on phone...", flush=True)
            elif code == 86038:
                raise RuntimeError("QR code expired before scan.")
        if code == 0:
            # Parse cookies from both jar and redirect url query params
            cookies_list = []
            seen = set()
            for c in jar:
                if c.name in ("SESSDATA", "bili_jct", "DedeUserID", "DedeUserID__ckMd5", "sid"):
                    seen.add(c.name)
                    cookies_list.append({
                        "name": c.name,
                        "value": c.value,
                        "http_only": 1 if c.name == "SESSDATA" else 0,
                        "expires": int(c.expires or (time.time() + 180 * 86400)),
                        "secure": 0,
                    })
            # Fallback parse from d["url"] query string
            if d.get("url"):
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(d["url"]).query)
                for k in ("SESSDATA", "bili_jct", "DedeUserID", "DedeUserID__ckMd5", "sid"):
                    if k not in seen and k in qs and qs[k]:
                        cookies_list.append({
                            "name": k,
                            "value": qs[k][0],
                            "http_only": 1 if k == "SESSDATA" else 0,
                            "expires": int(time.time() + 180 * 86400),
                            "secure": 0,
                        })

            uid_vals = [c["value"] for c in cookies_list if c["name"] == "DedeUserID"]
            mid = int(uid_vals[0]) if uid_vals and uid_vals[0].isdigit() else 0
            payload = {
                "cookie_info": {
                    "cookies": cookies_list,
                    "domains": [".bilibili.com", ".biligame.com", ".bigfun.cn", ".bigfunapp.cn", ".dreamcast.hk"],
                },
                "sso": [
                    "https://passport.bilibili.com/api/v2/sso",
                    "https://passport.biligame.com/api/v2/sso",
                    "https://passport.bigfunapp.cn/api/v2/sso",
                ],
                "token_info": {
                    "access_token": "",
                    "expires_in": 15552000,
                    "mid": mid,
                    "refresh_token": d.get("refresh_token", ""),
                },
                "platform": "BiliWeb",
            }
            cookie_out = Path(args.cookie)
            cookie_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

            # Import into biliup managed account store
            imp = subprocess.run(
                [str(BILIUP_EXE), "auth", "import", str(cookie_out), "--name", args.account, "--activate", "--yes", "--json"],
                capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
            st = subprocess.run(
                [str(BILIUP_EXE), "-u", str(cookie_out), "auth", "status", "--account", args.account, "--json"],
                capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
            # Clean up temporary QR code images
            for p in (qr_path, Path(args.qr_copy) if args.qr_copy else None):
                if p and p.exists():
                    try:
                        p.unlink()
                    except Exception:
                        pass
            print(f"[LOGIN SUCCESS] account={args.account} uid={mid} import_rc={imp.returncode}", flush=True)
            print("[AUTH STATUS]", st.stdout.strip(), flush=True)
            return

    raise RuntimeError("Login timed out waiting for QR scan.")


if __name__ == "__main__":
    main()
