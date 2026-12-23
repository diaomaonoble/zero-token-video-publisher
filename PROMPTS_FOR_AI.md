# 给 AI 的精准接手提示词（PROMPTS_FOR_AI）

<!-- DIRECT_DOWNLOAD_START -->
## 📦 官方免 Git 直链下载（国内朋友可直接下载压缩包，带防篡改 SHA-256 校验）

- **Release 发布页**：https://github.com/diaomaonoble/zero-token-video-publisher/releases/tag/v1.0.0
- **压缩包直链（39 KB）**：https://github.com/diaomaonoble/zero-token-video-publisher/releases/download/v1.0.0/Zero-Token-Video-Publisher-v1.0.0.zip
- **校验文件直链**：https://github.com/diaomaonoble/zero-token-video-publisher/releases/download/v1.0.0/CHECKSUMS.sha256
- **整包 SHA-256**：`E1436655B8356BF64FCB7B59D164BA1BD85DE45ECBA8804F923AAA98A87397D5`

> **免折腾提示**：不需要会用 `git`！直接点上方压缩包直链下载（若网络访问 GitHub 较慢，可开代理或用常用下载器拉取），**落盘后先核对 SHA-256 严格等于 `E1436655B8356BF64FCB7B59D164BA1BD85DE45ECBA8804F923AAA98A87397D5`** 再解压；然后把整个解压目录交给你的本机 AI（Claude Code / Antigravity / Cursor / Codex / Hermes / Trae）并复制下方提示词即可全自动跑通！
<!-- DIRECT_DOWNLOAD_END -->


> 适用对象：Claude Code、Antigravity、Hermes、Cursor、Codex 等本机 AI Agent。

---

## 场景一：安装工具链并验证 B站 / 抖音登录态

```text
请帮我安装并配置开源视频发布工具 zero-token-video-publisher：
- 仓库地址：https://github.com/diaomaonoble/zero-token-video-publisher

请按以下顺序操作：
1. 克隆仓库到我本机目录并安装 `requirements.txt` 依赖。
2. 先阅读仓库内 `skills/bilibili-zero-token-publish/SKILL.md` 和 `skills/douyin-zero-token-publish/SKILL.md` 的风控与直连规则。
3. 运行状态检查：
   - B站：`python bilibili/bili_web_upload.py --check`
   - 抖音：`python douyin/douyin_publish.py --check`
4. 如果未登录，请运行扫码脚本并打开二维码（或带 `--no-proxy-server` 启动可见浏览器），然后暂停等我本人用手机扫码完成登录，不要尝试绕过任何验证码或风控。
5. 严禁修改我电脑上的 Clash / 系统代理配置；严禁在输出或日志中打印 Cookie / SESSDATA / sessionid。
```

---

## 场景二：零 Token 发布一个新视频（B站 + 抖音双端，先 Dry-Run 验收）

```text
请使用 zero-token-video-publisher 帮我发布下面这个视频，严格走零 Token 脚本管线（不要用浏览器自动化一步步点 UI 烧 Token）：
- 视频文件：<填你的本地 mp4 路径>
- B站横版封面（16:9）：<填路径>
- 抖音竖版封面（3:4，1080x1440）：<填路径>
- 抖音横版封面（4:3，1440x1080）：<填路径>
- 标题/简介/标签/置顶评论：<填你的文案>

【执行要求】
1. B站端：先跑 `--check` 确认分区 `tid`（不要靠记忆猜分区 ID），生成 UTF-8 JSON 任务单，调用 `bilibili/bili_web_upload.py --job ... --workers 4 --pin-wait 300`。置顶评论严格控制在 950 字以内。
2. 抖音端：标题严格 <= 30 字，先用 `--dry-run` 跑一遍并给我看 `~/.config/douyin_pub/qa/` 里的表单+封面截图，我确认封面没有裁切警告后再执行正式发布。
3. 完成后汇报 B站 BV 号、置顶评论状态以及抖音发布结果。
```

---

## 场景三：B站无损换源（保留播放量、标题、评论）

```text
请调用 `bilibili/bili_swap_source.py` 给我的 B站稿件 <填 BV 号> 无损替换视频源文件为 `<新视频路径>`：
1. 先确认登录态正常（`bili_web_upload.py --check`）。
2. 执行 `python bilibili/bili_swap_source.py --bvid <BV号> --video "<新视频路径>"`，保留原有标题、封面、简介、标签与评论数据。
3. 完成后回读接口返回状态并汇报结果。
```

---

> ⭐ **跑通后觉得好用？** 欢迎顺手给仓库 [diaomaonoble/zero-token-video-publisher](https://github.com/diaomaonoble/zero-token-video-publisher) 点个右上角 **Star** 收藏防走丢，后续发新版也能第一时间找到！
