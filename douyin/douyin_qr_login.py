import os
# -*- coding: utf-8 -*-
"""
Zero-Token Douyin Creator Studio QR Login CLI (Mainland Direct, zero proxy!).
- Opens https://creator.douyin.com/ in Edge headless with --no-proxy-server.
- Extracts the official QR image and writes it to --qr-copy (for Artifact display) + opens locally.
- Polls until login redirects to /creator-micro/ with a valid sessionid cookie.
- Saves Playwright storage_state strictly in private ~/.config/douyin_pub/storage_state.json.
- NEVER prints cookies, sessionid, or secrets.
"""
import argparse, base64, json, os, shutil, time
from pathlib import Path
from playwright.sync_api import sync_playwright

CONF_DIR = Path(os.environ.get("DOUYIN_PUB_CONFIG_DIR", str(Path.home() / ".config" / "douyin_pub")))
DEFAULT_STATE = CONF_DIR / "storage_state.json"

STEALTH_JS = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
"""


def save_data_url(src: str, out_path: Path):
    if "," in src:
        raw = base64.b64decode(src.split(",", 1)[1])
        out_path.write_bytes(raw)
        return True
    return False


def main():
    ap = argparse.ArgumentParser(description="Zero-Token Douyin Creator QR Login")
    ap.add_argument("--state", default=str(DEFAULT_STATE))
    ap.add_argument("--qr-out", default=str(CONF_DIR / "douyin_login_qr.png"))
    ap.add_argument("--qr-copy", default="")
    ap.add_argument("--timeout", type=int, default=240)
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--headed", action="store_true", help="Open visible Edge window on desktop for live QR scan")
    args = ap.parse_args()

    CONF_DIR.mkdir(parents=True, exist_ok=True)
    # Force direct Mainland route (zero overseas proxy IP!)
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        os.environ.pop(k, None)

    qr_path = Path(args.qr_out)
    state_path = Path(args.state)

    with sync_playwright() as p:
        launch_args = [
            "--no-sandbox",
            "--no-proxy-server",
            "--disable-blink-features=AutomationControlled",
            "--window-size=1180,820",
            "--window-position=160,80",
        ]
        try:
            browser = p.chromium.launch(channel="msedge", headless=(not args.headed), args=launch_args)
        except Exception:
            browser = p.chromium.launch(headless=(not args.headed), args=launch_args)

        ctx = browser.new_context(
            viewport={"width": 1160, "height": 760},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        )
        ctx.add_init_script(STEALTH_JS)
        page = ctx.new_page()
        page.bring_to_front()
        page.goto("https://creator.douyin.com/creator-micro/home", wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        page.wait_for_timeout(2000)

        # Click 登录 / 扫码登录 if present
        for lbl in ("登录", "立即登录", "扫码登录"):
            try:
                tab = page.get_by_text(lbl, exact=True).first
                if tab.count() and tab.is_visible():
                    tab.click(timeout=4000)
                    page.wait_for_timeout(1200)
            except Exception:
                pass

        qr_selectors = [
            'div#animate_qrcode_container img[src^="data:image"]',
            'div[class*="animate_qrcode_container"] img[src^="data:image"]',
            'div[class*="scan_qrcode_login_content"] img[src^="data:image"]',
            'img[aria-label="二维码"]',
            'img[class*="qrcode"]',
        ]
        got_qr = False
        for _ in range(15):
            for sel in qr_selectors:
                loc = page.locator(sel).first
                if loc.count():
                    box = loc.bounding_box()
                    src = loc.get_attribute("src") or ""
                    if src.startswith("data:image") and box and box["width"] >= 110 and abs(box["width"] - box["height"]) < 25:
                        save_data_url(src, qr_path)
                        got_qr = True
                        break
            if got_qr:
                break
            # Also check any square data:image/png >= 130x130
            square_src = page.evaluate("""() => {
                for (const img of document.querySelectorAll('img')) {
                    const r = img.getBoundingClientRect();
                    if (r.width >= 130 && r.height >= 130 && Math.abs(r.width - r.height) < 16 && img.src && img.src.startsWith('data:image')) {
                        return img.src;
                    }
                }
                return '';
            }""")
            if square_src:
                save_data_url(square_src, qr_path)
                got_qr = True
                break
            page.wait_for_timeout(1000)

        if not got_qr:
            page.screenshot(path=str(qr_path), full_page=False)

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
        logged_in = False
        while time.time() < deadline:
            time.sleep(2.0)
            url = page.url
            cookies = ctx.cookies()
            has_sess = any(c.get("name") == "sessionid" and c.get("value") for c in cookies)
            has_pub = False
            try:
                has_pub = page.get_by_text("发布视频").count() > 0 or "/creator-micro/" in url
            except Exception:
                pass
            if has_sess and has_pub:
                time.sleep(2.0)
                ctx.storage_state(path=str(state_path))
                logged_in = True
                break

        browser.close()

    for p_rm in (qr_path, Path(args.qr_copy) if args.qr_copy else None):
        if p_rm and p_rm.exists():
            try:
                p_rm.unlink()
            except Exception:
                pass

    if not logged_in:
        raise RuntimeError("Douyin QR login timed out before scan/confirmation.")
    print(f"[DOUYIN LOGIN SUCCESS] state saved -> {state_path}", flush=True)


if __name__ == "__main__":
    main()
