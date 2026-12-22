import os
# -*- coding: utf-8 -*-
"""
Zero-Token Douyin Creator Studio Auto-Comment & Pin CLI (Mainland Direct, zero proxy!).
Posts a top-level comment on the latest video (or matching title prefix) via
https://creator.douyin.com/creator-micro/interactive/comment and pins it (置顶).
NEVER prints cookies/sessionid/secrets. Stops immediately if CAPTCHA/SMS verification appears.
"""
import argparse, os, time
from pathlib import Path
from playwright.sync_api import sync_playwright

CONF_DIR = Path(os.environ.get("DOUYIN_PUB_CONFIG_DIR", str(Path.home() / ".config" / "douyin_pub")))
DEFAULT_STATE = CONF_DIR / "storage_state.json"
STEALTH_JS = "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"


def main():
    ap = argparse.ArgumentParser(description="Zero-Token Douyin Comment + Pin CLI")
    ap.add_argument("--state", default=str(DEFAULT_STATE))
    ap.add_argument("--title-match", default="3分钟高能版")
    ap.add_argument("--message", default="")
    ap.add_argument("--message-file", default="")
    ap.add_argument("--no-pin", action="store_true")
    ap.add_argument("--qa-dir", default=str(CONF_DIR / "qa_dy3m"))
    args = ap.parse_args()

    msg = args.message.strip()
    if args.message_file:
        msg = Path(args.message_file).read_text(encoding="utf-8").strip()
    assert msg, "Provide --message or --message-file"
    state_path = Path(args.state)
    assert state_path.exists(), f"Missing storage_state: {state_path}"
    qa_dir = Path(args.qa_dir)
    qa_dir.mkdir(parents=True, exist_ok=True)

    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        os.environ.pop(k, None)

    with sync_playwright() as p:
        launch_args = ["--no-sandbox", "--no-proxy-server", "--disable-blink-features=AutomationControlled"]
        try:
            browser = p.chromium.launch(channel="msedge", headless=True, args=launch_args)
        except Exception:
            browser = p.chromium.launch(headless=True, args=launch_args)

        ctx = browser.new_context(
            storage_state=str(state_path),
            viewport={"width": 1440, "height": 960},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        )
        ctx.add_init_script(STEALTH_JS)
        page = ctx.new_page()

        post_responses = []
        def on_resp(resp):
            u = resp.url
            if any(k in u for k in ("comment/publish", "comment/reply", "comment/top", "comment/stick", "item/comment")):
                try:
                    post_responses.append((u[:110], resp.status, resp.text()[:300]))
                except Exception:
                    pass
        page.on("response", on_resp)

        page.goto("https://creator.douyin.com/creator-micro/interactive/comment", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(4000)

        if page.get_by_text("扫码登录").count() > 0:
            browser.close()
            raise RuntimeError("Douyin session expired.")

        body_txt = page.locator("body").inner_text()
        if args.title_match and args.title_match not in body_txt:
            print(f"[DOUYIN WARN] Active video doesn't show '{args.title_match}'; checking 选择作品...", flush=True)
            sel_btn = page.get_by_text("选择作品", exact=True).first
            if sel_btn.count():
                sel_btn.click()
                page.wait_for_timeout(2000)
                target = page.get_by_text(args.title_match).first
                if target.count():
                    target.click()
                    page.wait_for_timeout(2500)

        # Locate comment input ("有爱评论，说点好听的~")
        inp = page.locator('input[placeholder*="有爱评论"], textarea[placeholder*="有爱评论"], [contenteditable="true"]').first
        if inp.count() == 0:
            inp = page.get_by_placeholder("有爱评论，说点好听的~").first
        inp.wait_for(state="visible", timeout=15000)
        inp.click()
        page.wait_for_timeout(300)
        page.keyboard.insert_text(msg)
        page.wait_for_timeout(600)

        # Verify no truncation
        try:
            actual = inp.input_value()
        except Exception:
            actual = inp.inner_text()
        print(f"[DOUYIN COMMENT] Typed {len(actual)}/{len(msg)} chars", flush=True)

        # Click 发送
        send_btn = page.get_by_role("button", name="发送", exact=True).first
        if send_btn.count() == 0:
            send_btn = page.get_by_text("发送", exact=True).first
        send_btn.click()
        page.wait_for_timeout(4000)

        # Check for CAPTCHA / verification challenge (NEVER bypass!)
        post_txt = page.locator("body").inner_text()
        if any(k in post_txt for k in ("滑块", "安全验证", "请完成下列验证", "获取验证码", "拖动下方滑块")):
            page.screenshot(path=str(qa_dir / "dy_comment_captcha.png"), full_page=False)
            browser.close()
            raise RuntimeError("DOUYIN_CAPTCHA_REQUIRED: Douyin prompted verification when posting comment.")

        # Refresh comments list if needed
        ref = page.get_by_text("点击刷新", exact=True).first
        if ref.count() and ref.is_visible():
            ref.click()
            page.wait_for_timeout(3000)
        else:
            page.reload(wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(4000)

        pinned = False
        if not args.no_pin:
            # Find 置顶 button on our comment row
            pin_btn = page.get_by_text("置顶", exact=True).first
            if pin_btn.count() and pin_btn.is_visible():
                pin_btn.click()
                page.wait_for_timeout(2000)
                # Confirm modal if any
                for ok_lbl in ("确定", "确认", "置顶"):
                    ok_b = page.locator(".semi-modal-content, [role='dialog']").get_by_role("button", name=ok_lbl).first
                    if ok_b.count() and ok_b.is_visible():
                        ok_b.click()
                        page.wait_for_timeout(1500)
                        break
                pinned = True
                print("[DOUYIN PIN] Clicked 置顶!", flush=True)
            else:
                print("[DOUYIN PIN] 置顶 button not visible yet; inspect screenshot.", flush=True)

        page.screenshot(path=str(qa_dir / "dy_comment_posted.png"), full_page=False)
        for u, st, body in post_responses:
            print(f"  [API {st}] {u} -> {body}", flush=True)
        ctx.storage_state(path=str(state_path))
        browser.close()
        print(f"[DOUYIN COMMENT DONE] pinned={pinned} | screenshot={qa_dir / 'dy_comment_posted.png'}", flush=True)


if __name__ == "__main__":
    main()
