import os
# -*- coding: utf-8 -*-
"""
Zero-Token Bilibili Auto-Comment & Pin CLI (reuses biliup cookies.json safely, NEVER prints secrets).
Usage:
  python bili_comment_pin.py --bvid BV1xxxxxxxx --message-file comment.txt [--wait-open 600]
  python bili_comment_pin.py --aid 123456789 --job job.json [--wait-open 600]
"""
import argparse, json, sys, time, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bili_direct import direct_urlopen

DEFAULT_COOKIE = Path(os.environ.get("BILIUP_CONFIG_DIR", str(Path.home() / ".config" / "biliup"))) / "cookies.json"


def load_biliup_cookies(cookie_path: Path):
    data = json.loads(cookie_path.read_text(encoding="utf-8"))
    cookies = {}
    ci = data.get("cookie_info") or {}
    for item in ci.get("cookies", []):
        k, v = item.get("name"), item.get("value")
        if k and v:
            cookies[k] = v
    if "SESSDATA" not in cookies or "bili_jct" not in cookies:
        raise RuntimeError("cookies.json missing SESSDATA or bili_jct; run biliup login first.")
    header = "; ".join(f"{k}={v}" for k, v in cookies.items())
    return header, cookies["bili_jct"]


def api_req(url: str, cookie_header: str, post_data: dict | None = None):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
        "Referer": "https://www.bilibili.com/",
        "Origin": "https://www.bilibili.com",
        "Cookie": cookie_header,
    }
    body = None
    if post_data is not None:
        body = urllib.parse.urlencode(post_data).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=headers)
    with direct_urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def resolve_aid(bvid: str, cookie_header: str) -> int:
    res = api_req(f"https://api.bilibili.com/x/web-interface/view?bvid={urllib.parse.quote(bvid)}", cookie_header)
    if res.get("code") == 0 and res.get("data", {}).get("aid"):
        return int(res["data"]["aid"])
    raise RuntimeError(f"Video not publicly visible yet (code={res.get('code')}, msg={res.get('message')})")


def main():
    ap = argparse.ArgumentParser(description="Zero-Token Bilibili Comment + Pin CLI")
    ap.add_argument("--cookie", default=str(DEFAULT_COOKIE))
    ap.add_argument("--bvid", default="")
    ap.add_argument("--aid", type=int, default=0)
    ap.add_argument("--job", default="", help="JSON publish job file containing pinned_comment")
    ap.add_argument("--message-file", default="")
    ap.add_argument("--wait-open", type=int, default=0, help="Seconds to wait for video audit before commenting")
    ap.add_argument("--no-pin", action="store_true")
    args = ap.parse_args()

    msg = ""
    if args.job:
        msg = json.loads(Path(args.job).read_text(encoding="utf-8")).get("pinned_comment", "")
    elif args.message_file:
        msg = Path(args.message_file).read_text(encoding="utf-8")
    msg = msg.strip()
    if not msg:
        raise SystemExit("Empty comment text.")

    cookie_header, csrf = load_biliup_cookies(Path(args.cookie))

    aid = args.aid
    deadline = time.time() + max(0, args.wait_open)
    while True:
        try:
            if not aid:
                if not args.bvid:
                    raise SystemExit("Provide --bvid or --aid")
                aid = resolve_aid(args.bvid, cookie_header)
            # Post reply
            res = api_req(
                "https://api.bilibili.com/x/v2/reply/add",
                cookie_header,
                {"oid": str(aid), "type": "1", "message": msg, "plat": "1", "csrf": csrf},
            )
            if res.get("code") == 0:
                rpid = res["data"]["rpid"]
                print(f"[OK] Comment posted! aid={aid}, rpid={rpid}")
                if not args.no_pin:
                    time.sleep(1.5)
                    pin = api_req(
                        "https://api.bilibili.com/x/v2/reply/top",
                        cookie_header,
                        {"oid": str(aid), "type": "1", "rpid": str(rpid), "action": "1", "csrf": csrf},
                    )
                    if pin.get("code") == 0:
                        print(f"[OK] Comment pinned! rpid={rpid}")
                    else:
                        print(f"[WARN] Pin returned code={pin.get('code')} msg={pin.get('message')}")
                return
            # 12002 / -404 / 12061 often mean still in audit review
            if time.time() < deadline and res.get("code") in (-404, 12002, 12003, 12061, 62002, 62004):
                print(f"[WAIT] Video still in review (code={res.get('code')} {res.get('message')}); retrying in 15s...", flush=True)
                time.sleep(15)
                continue
            raise RuntimeError(f"Comment failed: code={res.get('code')} msg={res.get('message')}")
        except Exception as e:
            if time.time() < deadline:
                print(f"[WAIT] {e}; retrying in 15s...", flush=True)
                time.sleep(15)
                continue
            raise


if __name__ == "__main__":
    main()
