import os
# -*- coding: utf-8 -*-
"""
Zero-Token Bilibili Native Web Studio Uploader (0 LLM tokens, single & batch high-frequency ready!)
Uses standard Bilibili Web QR Login cookies (~/.config/biliup/cookies.json: SESSDATA + bili_jct).
Flow:
  1. Verify Studio session (/x/web/archive/pre)
  2. Preupload -> UPOS multipart init -> multi-threaded chunked PUT upload with retries -> complete
  3. Upload custom cover (/x/vu/web/cover/up, JPEG base64)
  4. Submit archive (/x/vu/web/add/v3?csrf=...) -> returns exact bvid + aid
  5. Optional auto-comment & pin via bili_comment_pin.py
NEVER prints cookies, SESSDATA, bili_jct, or tokens.
"""
import argparse, base64, concurrent.futures, io, json, math, os, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from bili_direct import direct_urlopen

DEFAULT_COOKIE = Path(os.environ.get("BILIUP_CONFIG_DIR", str(Path.home() / ".config" / "biliup"))) / "cookies.json"
PIN_SCRIPT = Path(__file__).resolve().parent / "bili_comment_pin.py"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def load_cookies(cookie_path: Path):
    d = json.loads(cookie_path.read_text(encoding="utf-8"))
    ck_map = {c["name"]: c["value"] for c in (d.get("cookie_info") or {}).get("cookies", []) if c.get("name") and c.get("value")}
    if "SESSDATA" not in ck_map or "bili_jct" not in ck_map:
        raise RuntimeError("Missing SESSDATA or bili_jct in cookies.json. Run bili_qr_login.py first.")
    header = "; ".join(f"{k}={v}" for k, v in ck_map.items())
    return header, ck_map["bili_jct"]


def http_json(url: str, headers: dict, data: bytes | None = None, method: str | None = None, timeout: int = 30):
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with direct_urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def check_studio(cookie_header: str):
    h = {"User-Agent": UA, "Referer": "https://member.bilibili.com/platform/upload/video/frame", "Cookie": cookie_header}
    res = http_json("https://member.bilibili.com/x/vupre/web/archive/pre", h)
    if res.get("code") != 0:
        raise RuntimeError(f"Studio auth check failed: code={res.get('code')} msg={res.get('message')}")
    types = res.get("data", {}).get("typelist", [])
    tech_kids = []
    for t in types:
        for c in t.get("children", []):
            if any(k in c.get("name", "") for k in ("计算机", "软件", "野生", "科技", "科普", "数码", "极客")):
                tech_kids.append((t["name"], c["id"], c["name"]))
    return res, tech_kids


def upload_cover(cover_path: Path, cookie_header: str, csrf: str) -> str:
    # Convert cover cleanly to RGB JPEG (<= 2MB, 1920x1080)
    im = Image.open(cover_path).convert("RGB")
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92)
    b64 = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    body = urllib.parse.urlencode({"cover": b64, "csrf": csrf}).encode("utf-8")
    h = {
        "User-Agent": UA,
        "Referer": "https://member.bilibili.com/platform/upload/video/frame",
        "Origin": "https://member.bilibili.com",
        "Content-Type": "application/x-www-form-urlencoded",
        "Cookie": cookie_header,
    }
    res = http_json("https://member.bilibili.com/x/vu/web/cover/up", h, data=body, timeout=45)
    if res.get("code") != 0:
        raise RuntimeError(f"Cover upload failed: code={res.get('code')} msg={res.get('message')}")
    url = res["data"]["url"]
    print(f"[COVER OK] {url}", flush=True)
    return url


def upload_video_upos(video_path: Path, cookie_header: str, workers: int = 4, upcdn: str = ""):
    size = video_path.stat().st_size
    fname = video_path.name
    studio_h = {
        "User-Agent": UA,
        "Referer": "https://member.bilibili.com/platform/upload/video/frame",
        "Cookie": cookie_header,
    }
    q = {
        "name": fname,
        "size": str(size),
        "r": "upos",
        "profile": "ugcfx/bup",
        "ssl": "0",
        "version": "2.14.0.0",
        "build": "2140000",
        "os": "upos",
        "probe_version": "20221109",
    }
    if upcdn:
        q["upcdn"] = upcdn
    pre_url = "https://member.bilibili.com/preupload?" + urllib.parse.urlencode(q)
    pre = http_json(pre_url, studio_h, timeout=30)
    if pre.get("OK") != 1:
        raise RuntimeError(f"Preupload failed: {pre}")

    upos_uri = pre["upos_uri"].replace("upos://", "")
    auth = pre["auth"]
    endpoint = pre["endpoint"].lstrip("/")
    if not endpoint.startswith("http"):
        endpoint = "https://" + endpoint
    chunk_size = int(pre.get("chunk_size") or (4 * 1024 * 1024))
    biz_id = pre["biz_id"]
    bili_filename = Path(upos_uri).stem
    base_upos = f"{endpoint}/{upos_uri}"
    upos_h = {"User-Agent": UA, "X-Upos-Auth": auth}

    # 1. Init multipart upload
    init_url = f"{base_upos}?uploads&output=json&profile=ugcfx%2Fbup&filesize={size}&partsize={chunk_size}&biz_id={biz_id}"
    init_res = http_json(init_url, upos_h, data=b"", method="POST", timeout=30)
    upload_id = init_res["upload_id"]
    chunks = math.ceil(size / chunk_size)
    print(f"[UPOS INIT] {fname} ({size/(1024*1024):.1f} MB) | {chunks} chunks x {chunk_size/(1024*1024):.1f} MB | endpoint={endpoint}", flush=True)

    # 2. Multi-threaded chunk PUT with retry
    done_count = 0
    t0 = time.perf_counter()

    def put_chunk(idx: int):
        start = idx * chunk_size
        end = min(size, start + chunk_size)
        part_len = end - start
        with open(video_path, "rb") as f:
            f.seek(start)
            payload = f.read(part_len)
        params = urllib.parse.urlencode({
            "partNumber": idx + 1,
            "uploadId": upload_id,
            "chunk": idx,
            "chunks": chunks,
            "size": part_len,
            "start": start,
            "end": end,
            "total": size,
        })
        url = f"{base_upos}?{params}"
        headers = {
            "User-Agent": UA,
            "X-Upos-Auth": auth,
            "Content-Type": "application/octet-stream",
            "Content-Length": str(part_len),
        }
        for attempt in range(5):
            try:
                req = urllib.request.Request(url, data=payload, headers=headers, method="PUT")
                with direct_urlopen(req, timeout=90) as resp:
                    if resp.status == 200:
                        return {"partNumber": idx + 1, "eTag": "etag"}
            except Exception as e:
                if attempt == 4:
                    raise RuntimeError(f"Chunk {idx+1}/{chunks} failed after 5 retries: {e}")
                time.sleep(1.5 * (attempt + 1))

    parts = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(put_chunk, i) for i in range(chunks)]
        for fut in concurrent.futures.as_completed(futs):
            parts.append(fut.result())
            done_count += 1
            if done_count % max(1, chunks // 10) == 0 or done_count == chunks:
                el = max(0.1, time.perf_counter() - t0)
                mbps = (done_count * chunk_size / (1024 * 1024)) / el
                print(f"  [UPLOAD] {done_count:3d}/{chunks} ({100.0*done_count/chunks:5.1f}%) | ~{mbps:5.1f} MB/s", flush=True)

    parts.sort(key=lambda x: x["partNumber"])

    # 3. Complete multipart upload
    fin_params = urllib.parse.urlencode({
        "output": "json",
        "name": fname,
        "profile": "ugcfx/bup",
        "uploadId": upload_id,
        "biz_id": biz_id,
    })
    fin_url = f"{base_upos}?{fin_params}"
    fin_body = json.dumps({"parts": parts}).encode("utf-8")
    fin_h = {"User-Agent": UA, "X-Upos-Auth": auth, "Content-Type": "application/json; charset=UTF-8"}
    fin_res = http_json(fin_url, fin_h, data=fin_body, method="POST", timeout=45)
    if fin_res.get("OK") != 1:
        raise RuntimeError(f"UPOS complete failed: {fin_res}")
    print(f"[UPOS COMPLETE] filename={bili_filename} in {time.perf_counter()-t0:.1f}s", flush=True)
    return bili_filename


def submit_archive(job: dict, bili_filename: str, cover_url: str, cookie_header: str, csrf: str):
    tags = job.get("tags") or []
    tag_str = ",".join(tags) if isinstance(tags, list) else str(tags)
    payload = {
        "copyright": int(job.get("copyright", 1)),
        "videos": [{
            "filename": bili_filename,
            "title": job.get("part_title") or "P1",
            "desc": "",
            "cid": 0,
        }],
        "source": job.get("source", ""),
        "tid": int(job.get("tid", 95)),
        "cover": cover_url,
        "title": job["title"],
        "tag": tag_str,
        "desc_format_id": 0,
        "desc": job.get("desc", ""),
        "dynamic": job.get("dynamic", ""),
        "subtitle": {"open": 0, "lan": ""},
        "open_elec": int(job.get("open_elec", 1)),
        "no_reprint": int(job.get("no_reprint", 1)),
        "web_os": 1,
    }
    if job.get("dtime"):
        payload["dtime"] = int(job["dtime"])

    h = {
        "User-Agent": UA,
        "Referer": "https://member.bilibili.com/platform/upload/video/frame",
        "Origin": "https://member.bilibili.com",
        "Content-Type": "application/json; charset=UTF-8",
        "Cookie": cookie_header,
    }
    url = f"https://member.bilibili.com/x/vu/web/add/v3?t={int(time.time()*1000)}&csrf={urllib.parse.quote(csrf)}"
    res = http_json(url, h, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), method="POST", timeout=45)
    if res.get("code") != 0:
        raise RuntimeError(f"Submit archive failed: code={res.get('code')} msg={res.get('message')}")
    data = res.get("data") or {}
    bvid = data.get("bvid", "")
    aid = int(data.get("aid", 0))
    print(f"[PUBLISHED] bvid={bvid} aid={aid} url=https://www.bilibili.com/video/{bvid}", flush=True)
    return {"bvid": bvid, "aid": aid, "url": f"https://www.bilibili.com/video/{bvid}", "title": job["title"]}


def main():
    ap = argparse.ArgumentParser(description="Zero-Token Bilibili Native Web Studio Uploader (Single & Batch)")
    ap.add_argument("--cookie", default=str(DEFAULT_COOKIE))
    ap.add_argument("--check", action="store_true", help="Only verify Studio login & print tech partition IDs")
    ap.add_argument("--job", help="Single publish job JSON")
    ap.add_argument("--batch", help="Batch publish JSON array")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--upcdn", default="", help="Optional CDN hint (e.g. bda2, tx, ws, qn)")
    ap.add_argument("--pin-wait", type=int, default=180, help="Wait seconds for audit before auto-posting & pinning comment (0=skip)")
    ap.add_argument("--batch-interval", type=int, default=30)
    args = ap.parse_args()

    cookie_path = Path(args.cookie)
    cookie_header, csrf = load_cookies(cookie_path)

    if args.check:
        _, tech_kids = check_studio(cookie_header)
        print("[STUDIO AUTH OK] Tech/Sci partitions:")
        for parent, tid, name in tech_kids:
            print(f"  tid={tid:4d}  {parent} -> {name}")
        return

    jobs = []
    if args.job:
        jobs.append(json.loads(Path(args.job).read_text(encoding="utf-8")))
    elif args.batch:
        jobs.extend(json.loads(Path(args.batch).read_text(encoding="utf-8")))
    else:
        raise SystemExit("Provide --check, --job <file.json>, or --batch <list.json>")

    # Verify session once before uploading
    check_studio(cookie_header)

    results = []
    for idx, job in enumerate(jobs):
        vpath = Path(job["video"])
        cpath = Path(job["cover"]) if job.get("cover") else None
        assert vpath.exists(), f"Missing video: {vpath}"
        if cpath:
            assert cpath.exists(), f"Missing cover: {cpath}"

        cover_url = upload_cover(cpath, cookie_header, csrf) if cpath else ""
        bili_fn = upload_video_upos(vpath, cookie_header, workers=args.workers, upcdn=args.upcdn)
        res = submit_archive(job, bili_fn, cover_url, cookie_header, csrf)
        results.append(res)

        if args.pin_wait > 0 and (job.get("pinned_comment") or "").strip():
            tmp_pin = DEFAULT_COOKIE.parent / "_last_pin_job.json"
            tmp_pin.write_text(json.dumps({"pinned_comment": job["pinned_comment"]}, ensure_ascii=False), encoding="utf-8")
            cmd = [sys.executable, str(PIN_SCRIPT), "--cookie", str(cookie_path), "--aid", str(res["aid"]), "--bvid", res["bvid"], "--job", str(tmp_pin), "--wait-open", str(args.pin_wait)]
            pr = subprocess.run(cmd)
            res["pinned_comment_ok"] = (pr.returncode == 0)

        if idx < len(jobs) - 1:
            time.sleep(args.batch_interval)

    print("\n=== ZERO-TOKEN PUBLISH SUMMARY ===")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
