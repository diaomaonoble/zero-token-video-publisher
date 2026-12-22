---
name: bilibili-zero-token-publish
description: Zero-token single & batch Bilibili video publishing, cover upload, and automatic comment pinning via native Web Studio UPOS APIs (no browser UI token burn). Use whenever publishing one or more videos to Bilibili, scheduling batch uploads, or auto-pinning top comments.
---

# Bilibili Zero-Token Single & Batch Video Publisher

Deterministic, **0 LLM token** Bilibili publishing toolchain installed at `bilibili/\`.
Bypasses browser automation completely (zero vision/DOM token cost, immune to Studio frontend redesigns).

## Core Tools
- **Per-Process Mainland Direct Guard**: `bilibili/\bili_direct.py` (automatically imported by all Bilibili scripts; enforces `ProxyHandler({})` + clears `HTTP_PROXY`/`HTTPS_PROXY`/`ALL_PROXY` inside each process without ever modifying Clash / system proxy config)
- **One-Time Official Web QR Login**: `bilibili/\bili_qr_login.py`
- **Single & Batch UPOS Uploader**: `bilibili/\bili_web_upload.py`
- **Auto Comment + Pin CLI**: `bilibili/\bili_comment_pin.py`
- **Zero-Token Source Swap (换源)**: `bilibili/\bili_swap_source.py` (`--bvid BV... --video new.mp4`, preserves all existing title/cover/desc/tags/views/comments via `/x/vupre/web/archive/view` + `/x/vu/web/edit`)
- **Private Credential Store (NEVER commit/log)**: `~/.config/biliup\cookies.json` (Web QR cookies valid ~180 days)

## Mandatory Pre-Flight Rules (Risk Control & OpSec)
1. **Built-in Mainland Direct Isolation (Zero Clash Edits)**:
   - All Bilibili scripts (`bili_qr_login.py`, `bili_web_upload.py`, `bili_swap_source.py`, `bili_comment_pin.py`, inbox/comment/reply tools) import `bili_direct.py`, which enforces per-process **Mainland Direct** via `urllib.request.build_opener(urllib.request.ProxyHandler({}))` and clears proxy env vars for child processes — preventing IP splits between Mainland phone/Douyin and overseas proxy IPs without ever touching Clash settings.
   - **NEVER switch proxy/IP mid-session during an active upload/login flow**; if re-authenticating, always scan via `bili_qr_login.py` (which now runs strictly over Mainland Direct).
2. **Secret Isolation**:
   - Keep `cookies.json` strictly under `~/.config/biliup\cookies.json`.
   - Delete temporary QR code PNGs immediately after login (`bili_qr_login.py` auto-deletes them).
   - NEVER print `SESSDATA`, `bili_jct`, `refresh_token`, or raw cookie JSON in logs, replies, or git repos.
3. **Always Verify Partition IDs (`--check`)**:
   - Do not guess `tid` from memory (e.g., `tid=95` is `科技→数码`, while **`tid=231`** is `科技→计算机技术`).
   - Run `python bili_web_upload.py --check` to verify Studio session & live partition list via `/x/vupre/web/archive/pre`.

## Verified Common Partition IDs (`tid`)
- `231`: 科技 → 计算机技术
- `230`: 科技 → 软件应用
- `233`: 科技 → 极客DIY
- `95`:  科技 → 数码
- `201`: 知识 → 科学科普
- `122`: 知识 → 野生技能协会

## Step-by-Step Usage (0 LLM Tokens After Setup)

### 1. Check Auth Status
```powershell
python bilibili/\bili_web_upload.py --check
```
If expired/missing, run one-time QR login (displays crisp PNG for phone Bilibili App scan):
```powershell
python bilibili/\bili_qr_login.py --timeout 180 --open
```

### 2. Single Video Publish (`--job`)
Create a UTF-8 JSON manifest (`job.json`):
```json
{
  "video": "./path/to/video.mp4",
  "cover": "./path/to/cover.png",
  "title": "视频标题（<=80字）",
  "copyright": 1,
  "tid": 231,
  "tags": ["标签1", "标签2"],
  "desc": "视频简介",
  "no_reprint": 1,
  "pinned_comment": "可选：过审后自动发布并置顶的评论"
}
```
*(Optional: add `"dtime": <10-digit unix timestamp >= now + 4h>` for scheduled publishing.)*

Run upload (4-thread chunked UPOS PUT + cover upload + `/x/vu/web/add/v3` submit):
```powershell
python bilibili/\bili_web_upload.py --job job.json --workers 4 --pin-wait 300
```

### 3. Batch High-Frequency Publish (`--batch`)
Put an array of job objects `[ { ... }, { ... } ]` in `batch.json` and run:
```powershell
python bilibili/\bili_web_upload.py --batch batch.json --workers 4 --batch-interval 30 --pin-wait 0
```

### 4. Standalone Delayed Pinned Comment (After Audit Passes)
```powershell
python bilibili/\bili_comment_pin.py --aid <AID> --job job.json --wait-open 1800
```

## Key Technical Notes (Verified Live)
- **`biliup-cli v1.5.0` vs Native Web Uploader**: `biliup-cli` requires a TV OAuth `access_token` (`platform: BiliTV`) and rejects pure Web QR cookies (`未知平台` / `-400`). Using `bili_web_upload.py` directly against `member.bilibili.com` Web Studio UPOS endpoints works natively with standard Web QR cookies (`SESSDATA` + `bili_jct`) with zero extra auth dependencies.
- **Studio Pre-Check URL**: Correct endpoint is `https://member.bilibili.com/x/vupre/web/archive/pre` (NOT `/x/web/archive/pre`, which returns HTTP 404).
- **Post-Upload Audit Delay & Comment Limit**: Newly submitted long videos stay in audit (`code -404 / 12002`) briefly before comments open; pass `--aid` + `--wait-open 1800` to `bili_comment_pin.py`. Bilibili enforces a strict **1,000-character hard limit** on comments (`code=12025`); keep pinned comments `<= 950` chars.
