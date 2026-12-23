---
name: vibe-knowledge-studio
description: 融合版「Vibe 知识大赏」精品科普短片工作室 v1.1。结合开源 vibe-knowledge（6 大爆款脚本母版、44 套视觉风格库、旁白对位铁律）与全自动工具链（new_project 一键建项、subset_fonts 跨平台 WOFF2 字体瘦身、mix_vibe_audio 7 种拟物音效与 112.9 BPM 闪避混音、qa_check 五合一质检）及 HyperFrames / Pillow 双渲染引擎。触发：做一期 Vibe 知识大赏 / 暖棕剧场风科普 / 黑金黑胶知识短片 / 带人物动画的深度科普。
---

# Vibe 知识大赏 · 融合版精品科普短片工作室 (v1.1)

本 Skill 融合了 `andyhuo520/vibe-knowledge` 的爆款叙事体系与跨平台（Windows `D:\AI-Video\vibe-video-kit` / Linux 云端 `~/ai-video`）全自动生产工具链。

---

## 一、爆款脚本 6 大母版与写稿四铁律

| 母版 | 适合主题 | 核心结构 |
|---|---|---|
| **A. 猜谜概念片** | 抽象概念（熵、凯利公式、贝叶斯、对折到月球） | 3 秒直觉题/反常识猜谜（先不出标题）→ 标题延后点题 → 小实验量化 → 反转升华 → 首尾回环 |
| **B. 两难选择片** | 博弈论、历史事件、三门问题 | 离奇事实开场 → 「换你选不选？」→ 推演经过 → 揭晓反转 → 结尾二选一回问 |
| **C. 痛点原理片** | 日常困扰 × 硬核原理（努力反退步、刷手机空虚、损失厌恶） | 具体日常挫折切入 → 揭晓底层原理 → **单一主道具贯穿变形** → 可执行破局 → 治愈回升 |
| **D. 一条主线片** | 认知演进、邓宁-克鲁格、学科脉络 | 局部盲区 → 镜头拉远暴露全局 → 螺旋升维 |
| **E. 闯关片** | 方法论、决策流程 | 关卡递进 → 陷阱 → 正解暴击 → 结尾「一屏秘籍总表」 |
| **F. 六面轮转片** | 观点对比、45–60s 快节奏 | 大问题 → 6 种视角轮转 → 结尾反问 |

- **写稿铁律**：① 前 3 秒必须用具体场景或问题抓人，严禁先上片头；② 标题延后；③ 单一主道具贯穿并空间变形；④ 所有上屏数字先写 `facts.md` 核对出处，非原始实验曲线必须标明「示意图」。

---

## 二、三套王牌视觉母版（横竖屏全覆盖，100% 离线零 CDN 依赖）

1. **16:9 暖棕剧场电影风（`--style theater`，默认首选，对标沃壤 R-W 49.7 万赞美学）**
   - **光影与底色**：深焦糖褐底色（`#17120D`–`#292016`）+ 左上角高斯羽化**斜射丁达尔暖光束** + 慢漂浮尘。
   - **材质与角色**：**极简白线小人**（支持 `face-smug / face-calm / face-stun / face-shock` 完整 4 态表情）+ **贴胶带暖米白纸质道具卡**（`#F2EAD9`）；可直接从 `components/theater_snippets.html` 复用组件。
   - **空间隐喻与去 UI 化**：镜头拉远或 3D 线框螺旋台阶升维；**零顶栏、零进度条、零多余频谱柱**，底部仅放无边框奶白粗宋体字幕。
2. **9:16 竖屏暖棕剧场电影风（`--style theater-9x16`，1080×1920 抖音/视频号专版）**
   - 上屏纸卡/3D 螺旋，中屏白线小人，字幕锁定在 `y ≈ 0.74H`（1430px），严格避开竖屏底部账号文案区与右侧互动按钮列。
3. **16:9 黑金黑胶风（`--style blackgold`，对标 freedomkey 42.8 万赞美学）**
   - 暗黑暖金嵌套 2.5D 透视框 + 居中粗宋体 + 发光环形表盘 + 112.9 BPM 节拍卡点。

---

## 三、v1.2 标准自动化工具链（Windows 与 Linux 云端通用）

> 工具路径：Windows 下位于 `D:\AI-Video\vibe-video-kit\tools\`（或 `D:\AI-Video\tools\`）；Linux 云端 `setup_cloud.sh` 执行后位于 `~/ai-video/tools/`。所有模板均引用本地 `assets/js/gsap.min.js`，断网沙箱亦可直接渲染。

1. **一键初始化新项目（全量等比缩放顶层与所有子场景时间轴）**：
   ```bash
   python <TOOLS>/new_project.py --name <slug> --style <theater|theater-9x16|blackgold> --duration <秒数>
   ```
2. **先声后画配音与音频合成**：
   - **内置 MiniMax 克隆配音引擎**：读取分段台词 JSON，自动调用 MiniMax 生成广播级人声、`timeline.json` 并可一键混入闪避 BGM（无密钥环境支持 `--dry-run` 离线估算时长）：
     ```bash
     python <TOOLS>/tts_minimax.py --script segments.json --out-dir <项目目录> --mix-bgm
     ```
   - **纯音乐卡点 + 拟物音效**（优先加载 `tools/assets/sfx/<kind>.wav` 真实采样，无采样时自动回退至 7 种纯代码合成音效 `paper / pen / tick / pop / whoosh / slam / chime`）：
     ```bash
     python <TOOLS>/mix_vibe_audio.py --bgm-only --duration <秒数> --out audio/bgm_master.wav --sfx audio/sfx.json
     ```
3. **跨平台轻量字体重打包（每次修改 HTML 文案后必跑，耗时 <1 秒）**：
   ```bash
   python <TOOLS>/subset_fonts.py --project <项目>/hf
   ```
   自动提取项目全部中英文字符，将系统宋体/黑体裁剪为几十 KB 的 `assets/fonts/serif-sub.woff2` 与 `sans-sub.woff2`，彻底消除 2MB 内联警告与 Linux 方块字，严禁使用 emoji。
4. **抽帧目视审查（正式渲染前必做）**：
   - 运行 `npx hyperframes snapshot` 抽取每幕关键帧，使用 `read_file` 逐张目视确认：**零文字重叠、零孤字折行、零方块字**。
   - 注意 GSAP 同一元素多次补间时后续用 `.to()` 或 `immediateRender: false`。
5. **正式渲染与五合一自动质检（交付前必跑）**：
   ```bash
   npx hyperframes render --output <成片.mp4> --fps 30
   python <TOOLS>/qa_check.py --video <成片.mp4>
   ```
   `qa_check.py` 自动验证 1920×1080 流规格、**FFmpeg 全片 0 错误解码**、LUFS 响度、无超 3.5s 死帧，并输出 2×2 接触表与质检 JSON。确认 `"ok": true` 后附简短发布文案交付。
