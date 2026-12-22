import os
# -*- coding: utf-8 -*-
"""Read-only Bilibili comments, Studio replies, and recent DMs inspector (never logs cookies/secrets)."""
import json, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bili_direct import direct_urlopen

d = json.loads(Path(os.environ.get("BILIUP_CONFIG_DIR", str(Path.home() / ".config" / "biliup"))) / "cookies.json".read_text(encoding="utf-8"))
ck = "; ".join(f"{c['name']}={c['value']}" for c in d["cookie_info"]["cookies"])
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0", "Referer": "https://www.bilibili.com/", "Cookie": ck}


def get(url):
    req = urllib.request.Request(url, headers=H)
    with direct_urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


v = get("https://api.bilibili.com/x/web-interface/view?bvid=BV1KDUozLEkE")
print("=== STAT ===", (v.get("data") or {}).get("stat"))

print("\n=== ALL COMMENTS (by time) ===")
r = get("https://api.bilibili.com/x/v2/reply/main?type=1&oid=117822243995751&mode=2&ps=30")
for x in ((r.get("data") or {}).get("replies") or []):
    m = x.get("member") or {}
    ov = (m.get("official_verify") or {}).get("desc", "")
    print(f"[{x.get('rpid')}] {m.get('uname')} (mid={m.get('mid')}, verify={ov}) | like={x.get('like')} | rcount={x.get('rcount')}:")
    print("  ", (x.get("content") or {}).get("message", ""))
    if x.get("rcount", 0) > 0:
        sr = get(f"https://api.bilibili.com/x/v2/reply/reply?type=1&oid=117822243995751&root={x['rpid']}&ps=20&pn=1")
        for sub in ((sr.get("data") or {}).get("replies") or []):
            sm = sub.get("member") or {}
            sov = (sm.get("official_verify") or {}).get("desc", "")
            print(f"    -> {sm.get('uname')} (mid={sm.get('mid')}, verify={sov}): {(sub.get('content') or {}).get('message', '')}")

print("\n=== STUDIO REPLIES (incl. pending/hidden) ===")
try:
    st = get("https://member.bilibili.com/x/web/replies?order=ctime&filter=-1&is_hidden=0&type=1&oid=117822243995751&pn=1&ps=30")
    for item in (st.get("data") or []):
        print(f"  [STUDIO] {item.get('replier')} (mid={item.get('mid')}): {item.get('message')}")
except Exception as e:
    print("  Studio replies err:", e)

print("\n=== RECENT DMs ===")
try:
    s = get("https://api.vc.bilibili.com/session_svr/v1/session_svr/get_sessions?session_type=1&group_fold=1&unfollow_fold=0&sort_rule=2&size=12")
    for sess in ((s.get("data") or {}).get("session_list") or [])[:10]:
        tid = sess.get("talker_id")
        lm = sess.get("last_msg") or {}
        uinfo = {}
        try:
            uinfo = (get(f"https://api.bilibili.com/x/web-interface/card?mid={tid}").get("data") or {}).get("card") or {}
        except Exception:
            pass
        uname = uinfo.get("name", "")
        ov = (uinfo.get("Official") or {}).get("desc", "")
        print(f"  DM from {uname} (mid={tid}, verify={ov}, unread={sess.get('unread_count')}): {str(lm.get('content',''))[:260]}")
except Exception as e:
    print("  DM err:", e)
