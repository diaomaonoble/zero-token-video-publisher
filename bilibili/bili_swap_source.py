# -*- coding: utf-8 -*-
"""
Zero-Token Bilibili Video Source Swapper (换源 without losing views/likes/favs/comments!).
Reuses bili_web_upload.py UPOS uploader + /x/vupre/web/archive/view + /x/vu/web/edit.
"""
import argparse, json, sys, time, urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bili_web_upload import DEFAULT_COOKIE, UA, http_json, load_cookies, upload_video_upos


def fetch_archive(bvid: str, cookie_header: str):
    h = {"User-Agent": UA, "Referer": "https://member.bilibili.com/platform/upload/video/frame", "Cookie": cookie_header}
    res = http_json(f"https://member.bilibili.com/x/vupre/web/archive/view?bvid={urllib.parse.quote(bvid)}", h, timeout=20)
    if res.get("code") != 0:
        raise RuntimeError(f"archive/view failed: {res}")
    return res["data"]


def main():
    ap = argparse.ArgumentParser(description="Zero-Token Bilibili Swap Video Source (换源)")
    ap.add_argument("--bvid", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--cookie", default=str(DEFAULT_COOKIE))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--inspect-only", action="store_true")
    args = ap.parse_args()

    cookie_header, csrf = load_cookies(Path(args.cookie))
    data = fetch_archive(args.bvid, cookie_header)
    arc = data["archive"]
    vids = data["videos"]
    print(f"[ARCHIVE] aid={arc['aid']} bvid={arc['bvid']} title={arc['title']} tid={arc['tid']} cover={arc['cover']} parts={len(vids)} cid0={vids[0]['cid']}")
    if args.inspect_only:
        return

    vpath = Path(args.video)
    assert vpath.exists(), f"Video not found: {vpath}"
    new_fn = upload_video_upos(vpath, cookie_header, workers=args.workers)

    # Preserve every single existing metadata field and ONLY replace videos[0].filename!
    payload = {
        "aid": int(arc["aid"]),
        "copyright": int(arc["copyright"]),
        "videos": [{
            "filename": new_fn,
            "title": vids[0].get("title") or "P1",
            "desc": vids[0].get("desc") or "",
            "cid": int(vids[0]["cid"]),
        }],
        "source": arc.get("source") or "",
        "tid": int(arc["tid"]),
        "cover": arc["cover"],
        "title": arc["title"],
        "tag": arc["tag"],
        "desc_format_id": int(arc.get("desc_format_id") or 0),
        "desc": arc["desc"],
        "dynamic": arc.get("dynamic") or "",
        "subtitle": {"open": 0, "lan": ""},
        "no_reprint": int(arc.get("no_reprint") or 0),
        "handle_staff": False,
        "recreate": -1,
        "web_os": 1,
    }
    h = {
        "User-Agent": UA,
        "Referer": f"https://member.bilibili.com/platform/upload/video/frame?type=edit&bvid={args.bvid}",
        "Origin": "https://member.bilibili.com",
        "Content-Type": "application/json; charset=UTF-8",
        "Cookie": cookie_header,
    }
    url = f"https://member.bilibili.com/x/vu/web/edit?t={int(time.time()*1000)}&csrf={urllib.parse.quote(csrf)}"
    res = http_json(url, h, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), method="POST", timeout=45)
    if res.get("code") != 0:
        raise RuntimeError(f"Swap source (/x/vu/web/edit) failed: code={res.get('code')} msg={res.get('message')}")
    print(f"[SWAP SOURCE SUCCESS] bvid={args.bvid} aid={arc['aid']} new_filename={new_fn} -> {res.get('data')}")


if __name__ == "__main__":
    main()
