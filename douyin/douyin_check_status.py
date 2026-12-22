# -*- coding: utf-8 -*-
"""Read-only Mainland-direct Douyin Creator Studio video stats & comment check (zero proxy)."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

STATE = Path(os.environ.get("DOUYIN_PUB_CONFIG_DIR", str(Path.home() / ".config" / "douyin_pub"))) / "storage_state.json"
QA = Path(os.environ.get("DOUYIN_PUB_CONFIG_DIR", str(Path.home() / ".config" / "douyin_pub"))) / "qa"
QA.mkdir(parents=True, exist_ok=True)
STEALTH_JS = "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"


def main():
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        os.environ.pop(k, None)

    with sync_playwright() as p:
        b = p.chromium.launch(
            channel="msedge",
            headless=True,
            args=["--no-sandbox", "--no-proxy-server", "--disable-blink-features=AutomationControlled"],
        )
        ctx = b.new_context(
            storage_state=str(STATE),
            viewport={"width": 1440, "height": 960},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
        )
        ctx.add_init_script(STEALTH_JS)
        pg = ctx.new_page()
        pg.goto("https://creator.douyin.com/creator-micro/content/manage", wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(5000)
        print("DY_URL:", pg.url, flush=True)
        # Dismiss any shepherd guide popups
        pg.evaluate("() => document.querySelectorAll('.shepherd-element,.shepherd-modal-overlay-container').forEach(e=>e.remove())")
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(QA / "dy_manage_live.png"))
        txt = pg.evaluate("() => document.body.innerText")
        lines = [l.strip() for l in txt.splitlines() if l.strip()]
        # Print snippet around our new video
        for i, l in enumerate(lines):
            if "308天" in l or "木马监控" in l:
                print("--- DOUYIN VIDEO BLOCK ---")
                for s in lines[max(0, i-1):min(len(lines), i+24)]:
                    print(" ", s)
                break
        else:
            print("VIDEO_NOT_FOUND_IN_TOP_LIST; first 40 lines:")
            for s in lines[:40]:
                print(" ", s)
        ctx.storage_state(path=str(STATE))
        b.close()


if __name__ == "__main__":
    main()
