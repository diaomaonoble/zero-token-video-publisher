---
name: douyin-zero-token-publish
description: Zero-token single & batch Douyin Creator Studio video publishing with Mainland-direct IP isolation, dual 3:4 portrait + 16:9 landscape covers, and live desktop Edge CDP login. Use whenever publishing one or more videos to Douyin without burning browser UI tokens.
---

# Douyin Zero-Token Single & Batch Video Publisher

Deterministic, **0 LLM token** Douyin Creator Studio publishing toolchain installed at `douyin/\`.

> **Why not official `douyin-open-cli`?** ByteDance's official `douyin-open-cli v1.0.12` (installed at `%LOCALAPPDATA%\douyin-open-cli\bin\douyin-open-cli.exe`) removed video upload/write commands and is **read-only** (`video list/text/parse`, `user favorites`). Use `douyin_publish.py` for zero-token video publishing.

## Core Tools
- **Mainland-Direct Live Login Capture**: `douyin/\douyin_cdp_capture.py` (pairs with `h-desktop-control` `desktop_launch` visible Edge)
- **Single & Batch 0-Token Uploader**: `douyin/\douyin_publish.py`
- **Private Session Store (NEVER commit/log)**: `~/.config/douyin_pub\storage_state.json`
- **Isolated Edge Login Profile**: `~/.config/douyin_pub\edge_profile`

## Mandatory Risk-Control & OpSec Rules
1. **Mainland Direct IP Only (`--no-proxy-server`)**:
   - Always launch both login Edge and headless `douyin_publish.py` with `--no-proxy-server` and cleared `HTTP_PROXY`/`HTTPS_PROXY`/`ALL_PROXY` env vars so Douyin sees native Mainland IP (NEVER overseas proxy!).
2. **Visible Desktop Login (Do NOT screenshot static headless QR)**:
   - Douyin Creator Studio QR codes expire rapidly (~60s), and `run_command` GUI windows launch in a hidden background desktop.
   - To log in cleanly, call MCP `h-desktop-control` → `desktop_launch` with `<path-to-msedge-or-chrome>` and args:
     `["--remote-debugging-port=9233", "--no-proxy-server", "--user-data-dir=~/.config/douyin_pub\\edge_profile", "--window-size=1180,820", "https://creator.douyin.com/creator-micro/home"]`
   - Simultaneously run `douyin_cdp_capture.py` to capture `storage_state.json` the moment `sessionid` + `/creator-micro/` appear.
3. **Dual Aspect-Ratio Covers (3:4 Portrait + 4:3 Landscape!)**:
   - Douyin's portrait cover slot is **3:4 (`1080×1440`)** and its horizontal cover slot is **4:3 (`1440×1080`)** — NOT 16:9! Uploading a 16:9 Bilibili cover directly into Douyin's 4:3 horizontal slot triggers Douyin's `封面不佳·文字展示不全` traffic-penalty warning.
   - Always supply a dedicated **3:4 (`1080×1440`)** `"cover_portrait"` AND a dedicated **4:3 (`1440×1080`)** `"cover"` so both slots pass Douyin's cover quality detector cleanly; `douyin_publish.py` uploads both inside the cover modal using `.semi-upload:has(.semi-upload-drag-area-main-text) input.semi-upload-hidden-input` (avoiding the AI-cover reference input trap).
4. **Title & Secret Hygiene**:
   - Douyin video title max length is **30 characters** (auto-truncated to 30 chars); put full detail + up to 5 `#hashtags` in `"desc"` and `"tags"`.
   - NEVER log or commit `storage_state.json` or `sessionid`.

## Step-by-Step Usage (0 LLM Tokens After First Login)

### 1. Check Session State
```powershell
python douyin/\douyin_publish.py --check
```

### 2. Single Video Publish (`--job`)
Create a UTF-8 JSON manifest (`douyin_job.json`):
```json
{
  "video": "./path/to/video.mp4",
  "cover": "./path/to/cover_16x9.png",
  "cover_portrait": "./path/to/cover_3x4.png",
  "title": "30字以内爆款标题",
  "desc": "完整正文简介（<=1000字）",
  "tags": ["网络安全", "电脑技巧", "隐私安全", "AI", "硬核科普"]
}
```
Run headless 0-token upload (saves pre/post QA screenshots to `~/.config/douyin_pub/qa/`):
```powershell
python douyin/\douyin_publish.py --job douyin_job.json
```
*(Add `--dry-run` to fill the form + upload covers + inspect QA screenshot without clicking Publish.)*

### 3. Batch High-Frequency Publish (`--batch`)
```powershell
python douyin/\douyin_publish.py --batch douyin_batch.json --batch-interval 30
```
