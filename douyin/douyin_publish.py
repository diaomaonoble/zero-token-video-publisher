import os
# -*- coding: utf-8 -*-
"""
Zero-Token Douyin Creator Studio Single & Batch Video Publisher CLI (Mainland Direct, zero proxy!).
- 0 LLM tokens per upload (deterministic Playwright + Edge --no-proxy-server using saved storage_state.json).
- Handles: video upload, wait-until-complete, title (<=30 chars), description + #tags,
  16:9 landscape cover upload (non-AI slot), overlay cleanup, optional schedule, and publish verification.
- NEVER prints cookies/sessionid/secrets.
"""
import argparse, json, os, time
from pathlib import Path
from playwright.sync_api import sync_playwright

CONF_DIR = Path(os.environ.get("DOUYIN_PUB_CONFIG_DIR", str(Path.home() / ".config" / "douyin_pub")))
DEFAULT_STATE = CONF_DIR / "storage_state.json"
STEALTH_JS = "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"


def native_click(page, locator) -> bool:
    try:
        locator.scroll_into_view_if_needed(timeout=4000)
    except Exception:
        pass
    try:
        box = locator.bounding_box()
    except Exception:
        box = None
    if not box:
        try:
            locator.click(timeout=6000)
            return True
        except Exception:
            return False
    x = box["x"] + box["width"] / 2
    y = box["y"] + box["height"] / 2
    try:
        page.mouse.move(x, y)
        time.sleep(0.12)
        page.mouse.click(x, y)
        time.sleep(0.18)
        page.evaluate(
            """({x, y}) => {
                const el = document.elementFromPoint(x, y);
                if (!el) return;
                const opts = {bubbles:true,cancelable:true,composed:true,clientX:x,clientY:y,view:window,pointerId:1,pointerType:'mouse',isPrimary:true,button:0,buttons:1};
                for (const t of ['pointerover','pointerenter','pointerdown','mousedown','pointerup','mouseup','click']) {
                    const C = t.startsWith('pointer') ? PointerEvent : MouseEvent;
                    try { el.dispatchEvent(new C(t, opts)); } catch(e) { try { el.dispatchEvent(new MouseEvent(t, opts)); } catch(_) {} }
                }
            }""",
            {"x": x, "y": y},
        )
        return True
    except Exception:
        return False


def clear_overlays(page):
    try:
        page.keyboard.press("Escape")
    except Exception:
        pass
    try:
        page.evaluate("""() => {
            if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
            document.querySelectorAll('.shepherd-element,.shepherd-modal-overlay-container').forEach(e=>e.remove());
            document.querySelectorAll('[class*="mention-wrapper"]').forEach(e=>{ const p=e.closest('.semi-portal'); (p||e).remove(); });
            document.querySelectorAll('.semi-portal').forEach(e=>{ if(!e.querySelector('.semi-modal, .semi-modal-content')) e.remove(); });
        }""")
    except Exception:
        pass
    page.wait_for_timeout(400)


def set_covers(page, landscape_path: Path | None, portrait_path: Path | None):
    if not landscape_path and not portrait_path:
        return True
    print(f"[DOUYIN] Setting covers: portrait={portrait_path.name if portrait_path else None}, landscape={landscape_path.name if landscape_path else None}", flush=True)
    clear_overlays(page)
    cover_area = page.locator('[class*="cover-"]').filter(has=page.locator("img")).first
    if cover_area.count() == 0:
        cover_area = page.locator('[class*="cover"]').first

    modal_sel = "div.dy-creator-content-modal"
    modal = page.locator(modal_sel).first
    opened = False
    try:
        cover_area.wait_for(state="visible", timeout=8000)
    except Exception:
        pass
    page.wait_for_timeout(1200)

    for attempt in range(5):
        trigger = None
        for _ in range(3):
            try:
                cover_area.hover(force=True)
                page.wait_for_timeout(500)
            except Exception:
                pass
            for txt in ("编辑封面", "选择封面", "设置封面"):
                t = page.get_by_text(txt, exact=True).first
                if t.count() and t.is_visible():
                    trigger = t
                    break
            if trigger is not None:
                break
        native_click(page, trigger or cover_area)
        try:
            page.wait_for_selector(modal_sel, timeout=5000)
            opened = True
            break
        except Exception:
            continue

    if not opened:
        print("[DOUYIN WARN] Cover modal did not open; continuing with default cover.", flush=True)
        return False

    page.wait_for_timeout(1200)

    def upload_in_tab(tab_label: str, img_path: Path, optional_tab: bool = False):
        tab = modal.get_by_text(tab_label, exact=True).first
        if tab.count() > 0:
            try:
                tab.click(timeout=3000)
                page.wait_for_timeout(900)
            except Exception:
                pass
        elif optional_tab:
            print(f"[DOUYIN] Tab '{tab_label}' not present (vertical video single-cover mode); skipping.", flush=True)
            return
        up_input = modal.locator('.semi-upload:has(.semi-upload-drag-area-main-text) input.semi-upload-hidden-input').first
        if up_input.count() == 0:
            up_input = modal.locator("input.semi-upload-hidden-input").last
        up_input.set_input_files(str(img_path))
        page.wait_for_timeout(3500)
        print(f"[DOUYIN] Uploaded {tab_label}: {img_path.name}", flush=True)

    # Upload 3:4 portrait cover first, then 4:3 landscape cover ONLY if that tab exists!
    if portrait_path:
        upload_in_tab("设置竖封面", portrait_path, optional_tab=False)
    if landscape_path:
        upload_in_tab("设置横封面", landscape_path, optional_tab=bool(portrait_path))

    def finish_btn():
        b = modal.get_by_role("button", name="完成", exact=True).first
        if b.count() == 0:
            b = modal.locator("button.semi-button").filter(has_text="完成").first
        return b

    for _ in range(30):
        b = finish_btn()
        if b.count():
            cls = b.get_attribute("class") or ""
            if "semi-button-disabled" not in cls:
                break
        page.wait_for_timeout(500)

    for _ in range(4):
        b = finish_btn()
        if b.count() and b.is_visible():
            try:
                b.click(timeout=4000)
            except Exception:
                pass
            page.wait_for_timeout(1200)
            if modal.count() == 0:
                print("[DOUYIN] Covers applied!", flush=True)
                return True
            native_click(page, b)
            page.wait_for_timeout(1200)
            if modal.count() == 0:
                print("[DOUYIN] Covers applied!", flush=True)
                return True
        for cname in ("确定", "确认", "仍然完成", "继续"):
            cbtn = page.locator(".semi-modal-content").get_by_role("button", name=cname, exact=True).first
            if cbtn.count() and cbtn.is_visible():
                native_click(page, cbtn)
                page.wait_for_timeout(1200)
                break
        if modal.count() == 0:
            print("[DOUYIN] Covers applied!", flush=True)
            return True
    print("[DOUYIN WARN] Cover modal remained open after retries; pressing Escape.", flush=True)
    page.keyboard.press("Escape")
    return False


def publish_one(job: dict, state_path: Path, dry_run: bool = False, qa_dir: Path | None = None):
    video = Path(job["video"])
    cover = Path(job["cover"]) if job.get("cover") else None
    cover_portrait = Path(job["cover_portrait"]) if job.get("cover_portrait") else None
    assert video.exists(), f"Missing video: {video}"
    if cover:
        assert cover.exists(), f"Missing cover: {cover}"
    if cover_portrait:
        assert cover_portrait.exists(), f"Missing portrait cover: {cover_portrait}"
    assert state_path.exists(), f"Missing Douyin storage_state.json: {state_path}. Run douyin_qr_login.py first."

    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        os.environ.pop(k, None)

    title = (job.get("title") or "").strip()[:30]
    desc = (job.get("desc") or "").strip()
    tags = job.get("tags") or []

    with sync_playwright() as p:
        launch_args = [
            "--no-sandbox",
            "--no-proxy-server",
            "--disable-blink-features=AutomationControlled",
        ]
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
        page.goto("https://creator.douyin.com/creator-micro/content/upload", wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(3000)

        if page.get_by_text("扫码登录").count() > 0 or page.get_by_text("手机号登录").count() > 0:
            browser.close()
            raise RuntimeError("Douyin session expired; run douyin_qr_login.py again.")

        # 1. Attach video file
        up_inp = page.locator("input.upload-btn-input, div[class^='container'] input[accept]").first
        if up_inp.count() == 0:
            up_inp = page.locator("input[type='file']").first
        up_inp.wait_for(state="attached", timeout=60000)
        print(f"[DOUYIN] Uploading video: {video.name} ({video.stat().st_size/(1024*1024):.1f} MB) | url={page.url}", flush=True)
        up_inp.set_input_files(str(video), timeout=60000)
        print("[DOUYIN] File attached to input; waiting for publish form redirect...", flush=True)

        # Wait for redirect to publish form
        for sec in range(90):
            if "/content/publish" in page.url or "/content/post/video" in page.url:
                break
            if sec == 20 and qa_dir:
                qa_dir.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(qa_dir / "douyin_upload_wait20s.png"), full_page=False)
            time.sleep(1.0)
        print(f"[DOUYIN] Entered publish page: {page.url}", flush=True)

        # 2. Fill title + description + #tags
        title_inp = page.locator('input[placeholder*="填写作品标题"]').first
        title_inp.wait_for(state="visible", timeout=120000)
        title_inp.fill(title)
        print(f"[DOUYIN] Title filled ({len(title)} chars): {title}", flush=True)

        editor = page.locator('div.zone-container[contenteditable="true"]').first
        editor.wait_for(state="visible", timeout=60000)
        editor.click()
        page.keyboard.press("Control+KeyA")
        page.keyboard.press("Delete")
        if desc:
            page.keyboard.insert_text(desc)
        for tg in tags[:5]:
            page.keyboard.insert_text(f" #{tg} ")
            page.wait_for_timeout(250)
        page.keyboard.press("Escape")
        print(f"[DOUYIN] Description + {len(tags[:5])} hashtags filled.", flush=True)

        # 3. Wait until video upload reaches 100% ("重新上传" appears)
        t_up = time.perf_counter()
        while time.perf_counter() - t_up < 900:
            if page.locator('[class^="long-card"] div:has-text("重新上传")').count() > 0 or page.get_by_text("重新上传").count() > 0:
                print(f"[DOUYIN] Video upload 100% complete in {time.perf_counter()-t_up:.1f}s!", flush=True)
                break
            if page.locator('div.progress-div > div:has-text("上传失败")').count() > 0:
                raise RuntimeError("Douyin reported 上传失败 during upload.")
            time.sleep(3.0)
        else:
            raise RuntimeError("Timed out waiting for Douyin video upload to finish.")

        # 4. Upload 3:4 portrait + 16:9 landscape covers
        if cover or cover_portrait:
            set_covers(page, cover, cover_portrait)

        clear_overlays(page)
        if qa_dir:
            qa_dir.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(qa_dir / "douyin_pre_publish.png"), full_page=True)

        if dry_run:
            print("[DOUYIN DRY-RUN] Form populated & screenshot saved; skipping click Publish.", flush=True)
            browser.close()
            return {"status": "dry_run", "title": title}

        # 5. Click Publish button and wait for /content/manage redirect (or SMS/risk verification detection)
        pub_btn = page.get_by_role("button", name="发布", exact=True).first
        pub_btn.scroll_into_view_if_needed(timeout=5000)
        native_click(page, pub_btn)
        print("[DOUYIN] Clicked Publish; verifying submission...", flush=True)

        published = False
        for _ in range(45):
            time.sleep(1.5)
            if "/creator-micro/content/manage" in page.url:
                published = True
                break
            if page.get_by_text("请设置封面后再发布").count() > 0:
                rc = page.locator('[class^="recommendCover-"]').first
                if rc.count():
                    rc.click()
                    time.sleep(1)
                    ok = page.get_by_role("button", name="确定").first
                    if ok.count():
                        ok.click()
                    time.sleep(1)
                    native_click(page, pub_btn)
            if page.get_by_text("身份验证").count() > 0 or page.get_by_text("获取验证码").count() > 0:
                if qa_dir:
                    page.screenshot(path=str(qa_dir / "douyin_verify_needed.png"), full_page=True)
                browser.close()
                raise RuntimeError("DOUYIN_VERIFY_REQUIRED: Douyin prompted SMS/identity verification on Publish.")

        if qa_dir:
            page.screenshot(path=str(qa_dir / "douyin_post_publish.png"), full_page=False)
        ctx.storage_state(path=str(state_path))
        browser.close()

    if not published:
        raise RuntimeError("Did not confirm redirect to /creator-micro/content/manage within 65s.")
    print("[DOUYIN PUBLISHED] Video submitted cleanly -> creator-micro/content/manage!", flush=True)
    return {"status": "published", "title": title}


def main():
    ap = argparse.ArgumentParser(description="Zero-Token Douyin Single & Batch Publisher")
    ap.add_argument("--state", default=str(DEFAULT_STATE))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--job", help="Single JSON job")
    ap.add_argument("--batch", help="Batch JSON array")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--qa-dir", default=str(CONF_DIR / "qa"))
    ap.add_argument("--batch-interval", type=int, default=30)
    args = ap.parse_args()

    state_path = Path(args.state)
    if args.check:
        if not state_path.exists():
            print("DOUYIN_AUTH: missing")
            raise SystemExit(1)
        d = json.loads(state_path.read_text(encoding="utf-8"))
        has_sess = any(c.get("name") == "sessionid" and c.get("value") for c in d.get("cookies", []))
        print(f"DOUYIN_AUTH: {'present' if has_sess else 'invalid'}")
        raise SystemExit(0 if has_sess else 1)

    jobs = []
    if args.job:
        jobs.append(json.loads(Path(args.job).read_text(encoding="utf-8")))
    elif args.batch:
        jobs.extend(json.loads(Path(args.batch).read_text(encoding="utf-8")))
    else:
        raise SystemExit("Provide --check, --job <file.json>, or --batch <list.json>")

    qa_dir = Path(args.qa_dir)
    res = []
    for i, job in enumerate(jobs):
        res.append(publish_one(job, state_path, dry_run=args.dry_run, qa_dir=qa_dir))
        if i < len(jobs) - 1 and not args.dry_run:
            time.sleep(args.batch_interval)
    print("\n=== DOUYIN ZERO-TOKEN SUMMARY ===")
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
