import os
# -*- coding: utf-8 -*-
"""Wait for user to finish Douyin Creator Studio login in the visible Mainland-direct Edge window (CDP 9233),
then save storage_state.json cleanly to private ~/.config/douyin_pub/storage_state.json."""
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

STATE_PATH = Path(os.environ.get("DOUYIN_PUB_CONFIG_DIR", str(Path.home() / ".config" / "douyin_pub"))) / "storage_state.json"
STATE_PATH.parent.mkdir(parents=True, exist_ok=True)


def main():
    time.sleep(2.0)
    with sync_playwright() as p:
        browser = None
        for _ in range(15):
            try:
                browser = p.chromium.connect_over_cdp("http://127.0.0.1:9233")
                break
            except Exception:
                time.sleep(1.0)
        if not browser:
            raise RuntimeError("Could not connect to Edge CDP on 127.0.0.1:9233")

        print("[CDP CONNECTED] Watching visible Mainland-direct Edge for Douyin login...", flush=True)
        deadline = time.time() + 300
        saved = False
        while time.time() < deadline:
            time.sleep(2.0)
            for ctx in browser.contexts:
                cookies = ctx.cookies()
                has_sess = any(c.get("name") == "sessionid" and c.get("value") for c in cookies)
                if not has_sess:
                    continue
                for pg in ctx.pages:
                    try:
                        u = pg.url
                        has_pub = pg.get_by_text("发布视频").count() > 0
                        if has_pub or ("creator.douyin.com/creator-micro/" in u and "login" not in u.lower()):
                            time.sleep(2.0)
                            ctx.storage_state(path=str(STATE_PATH))
                            saved = True
                            break
                    except Exception:
                        pass
                if saved:
                    break
            if saved:
                break

        if not saved:
            raise RuntimeError("Timed out waiting for Douyin login in visible Edge window.")
        print(f"[DOUYIN LOGIN SAVED] -> {STATE_PATH}", flush=True)
        try:
            browser.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
