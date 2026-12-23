# Zero-Token Video Publisher (Bilibili & Douyin)

<!-- DIRECT_DOWNLOAD_START -->
## 📦 官方免 Git 直链下载（国内朋友可直接下载压缩包，带防篡改 SHA-256 校验）

- **Release 发布页**：https://github.com/diaomaonoble/zero-token-video-publisher/releases/tag/v1.0.0
- **压缩包直链（39 KB）**：https://github.com/diaomaonoble/zero-token-video-publisher/releases/download/v1.0.0/Zero-Token-Video-Publisher-v1.0.0.zip
- **校验文件直链**：https://github.com/diaomaonoble/zero-token-video-publisher/releases/download/v1.0.0/CHECKSUMS.sha256
- **整包 SHA-256**：`E1436655B8356BF64FCB7B59D164BA1BD85DE45ECBA8804F923AAA98A87397D5`

> **免折腾提示**：不需要会用 `git`！直接点上方压缩包直链下载（若网络访问 GitHub 较慢，可开代理或用常用下载器拉取），**落盘后先核对 SHA-256 严格等于 `E1436655B8356BF64FCB7B59D164BA1BD85DE45ECBA8804F923AAA98A87397D5`** 再解压；然后把整个解压目录交给你的本机 AI（Claude Code / Antigravity / Cursor / Codex / Hermes / Trae）并复制下方提示词即可全自动跑通！
<!-- DIRECT_DOWNLOAD_END -->


> **Publish to Bilibili & Douyin at 0 LLM Token cost — no fragile browser clicking, no vision-model bill, no proxy risk-control bans.**  
> **彻底告别拿 AI 点网页发视频烧 Token！B站 + 抖音原生零 Token 批量发片神器：内建大陆直连免疫代理风控、3:4/4:3 双封面自动避坑、无损换源、过审自动置顶评论。**

## Core Highlights (核心亮点)

### Bilibili (`bilibili/`)
- **Native Web Studio UPOS API** (`bili_web_upload.py`): 4-thread chunked upload + cover upload + `/x/vu/web/add/v3` submit using standard Web QR cookies (no TV OAuth dependency).
- **Zero-Token Source Swap (`bili_swap_source.py`)**: Replace a published video's media file (`--bvid BV... --video new.mp4`) while preserving existing title, cover, tags, description, views, and comments.
- **Auto Comment & Pin (`bili_comment_pin.py`)**: Polls until post-upload audit opens comments, posts your top comment (`<=950` chars guard), and pins it automatically.
- **Per-Process Mainland Direct Guard (`bili_direct.py`)**: Automatically bypasses system/Clash overseas proxies (`ProxyHandler({})` + clearing proxy env vars) inside the upload process without modifying your proxy software!

### Douyin (`douyin/`)
- **Zero-Token Headless Publisher (`douyin_publish.py`)**: Single & batch publishing + `--dry-run` QA screenshot mode before clicking Publish.
- **Dual-Ratio Cover Support (3:4 Portrait + 4:3 Landscape)**: Automatically fills both portrait (`1080×1440`) and horizontal (`1440×1080`) cover slots to avoid Douyin's `封面不佳·文字展示不全` warning.
- **Live Desktop Edge CDP Login (`douyin_cdp_capture.py`)**: Clean human QR scan on visible desktop browser with `--no-proxy-server`, capturing reusable `storage_state.json`.

### Agent Skills Included (`skills/`)
Drop `skills/bilibili-zero-token-publish` and `skills/douyin-zero-token-publish` into Claude Code, Antigravity, Hermes, or Cursor so your AI automatically publishes videos via deterministic scripts instead of clicking UI buttons!

## Quick Start

```bash
git clone https://github.com/diaomaonoble/zero-token-video-publisher.git
cd zero-token-video-publisher
pip install -r requirements.txt

# --- Bilibili ---
# 1. One-time Web QR login (saves to ~/.config/biliup/cookies.json)
python bilibili/bili_qr_login.py --timeout 180 --open
# 2. Check session & live partition IDs (tid)
python bilibili/bili_web_upload.py --check
# 3. Publish using a JSON job manifest
python bilibili/bili_web_upload.py --job examples/bili_job.example.json --workers 4 --pin-wait 300

# --- Douyin ---
# 1. Check session
python douyin/douyin_publish.py --check
# 2. Dry-run (fills form + uploads 3:4 & 4:3 covers + saves QA screenshot without publishing)
python douyin/douyin_publish.py --job examples/douyin_job.example.json --dry-run
```

> **交给 AI 自动操作？** 直接看 [PROMPTS_FOR_AI.md](./PROMPTS_FOR_AI.md) 复制提示词。

## Security & OpSec Rules
- Credentials stay strictly under `~/.config/biliup/` and `~/.config/douyin_pub/` (override via `BILIUP_CONFIG_DIR` / `DOUYIN_PUB_CONFIG_DIR`). **Never commit cookies or `storage_state.json`.**
- Human login / QR scanning / CAPTCHA is always completed directly by the account owner.
- Use responsibly on your own creator accounts in compliance with platform rules.

## ⭐ 支持与交流

如果这个工具帮你省下了时间，欢迎顺手点一下右上角的 **⭐ Star** 收藏防走丢，也让更多有需要的朋友看到！  
遇到问题或有改进想法，欢迎直接提 [Issue](https://github.com/diaomaonoble/zero-token-video-publisher/issues) 或 PR。

## License
MIT
