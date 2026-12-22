import os
# -*- coding: utf-8 -*-
"""Dump all current Bilibili comments, sub-replies, live stats, and Huorong DM status for BV1KDUozLEkE."""
import json, sys, urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bili_direct import direct_urlopen

d = json.loads(Path(os.environ.get("BILIUP_CONFIG_DIR", str(Path.home() / ".config" / "biliup"))) / "cookies.json".read_text(encoding="utf-8"))
ck = "; ".join(f"{c['name']}={c['value']}" for c in d["cookie_info"]["cookies"])
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0", "Referer": "https://www.bilibili.com/", "Cookie": ck}
get = lambda u: json.loads(direct_urlopen(urllib.request.Request(u, headers=H), timeout=15).read().decode("utf-8"))

v = get("https://api.bilibili.com/x/web-interface/view?bvid=BV1KDUozLEkE")
print("=== LIVE STAT ===", (v.get("data") or {}).get("stat"))

print("\n=== HUORONG DM ===")
m = get("https://api.vc.bilibili.com/svr_sync/v1/svr_sync/fetch_session_msgs?talker_id=315523348&session_type=1&size=10")
for msg in reversed((m.get("data") or {}).get("messages") or []):
    ts = datetime.fromtimestamp(msg.get("timestamp", 0)).strftime("%Y-%m-%d %H:%M:%S")
    who = "ME" if str(msg.get("sender_uid")) == "84064954" else "HUORONG"
    print(f"  [{ts}] {who}: {msg.get('content')}")

print("\n=== ALL ROOT COMMENTS + SUB-REPLIES ===")
r = get("https://api.bilibili.com/x/v2/reply/main?type=1&oid=117822243995751&mode=2&ps=30")
replies = (r.get("data") or {}).get("replies") or []
out = []
for x in replies:
    m_u = x.get("member") or {}
    item = {
        "rpid": x["rpid"],
        "uname": m_u.get("uname", ""),
        "mid": m_u.get("mid"),
        "like": x.get("like", 0),
        "rcount": x.get("rcount", 0),
        "msg": (x.get("content") or {}).get("message", ""),
        "subs": [],
    }
    if item["rcount"] > 0:
        sr = get(f"https://api.bilibili.com/x/v2/reply/reply?type=1&oid=117822243995751&root={x['rpid']}&ps=20&pn=1")
        for sub in ((sr.get("data") or {}).get("replies") or []):
            sm = sub.get("member") or {}
            item["subs"].append({
                "rpid": sub["rpid"],
                "uname": sm.get("uname", ""),
                "mid": sm.get("mid"),
                "msg": (sub.get("content") or {}).get("message", ""),
            })
    out.append(item)

Path(os.environ.get("BILIUP_CONFIG_DIR", str(Path.home() / ".config" / "biliup"))) / "_latest_comments.json".write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
for it in out:
    print(f"\n[ROOT {it['rpid']}] {it['uname']} (like={it['like']}, subs={it['rcount']}): {it['msg']}")
    for s in it["subs"]:
        print(f"   -> [{s['rpid']}] {s['uname']}: {s['msg']}")
