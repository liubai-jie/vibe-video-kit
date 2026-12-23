# Vibe Video Kit v1.2 · 全自动深度科普视频工作室（Windows / 云端离线自包含版）

将打磨成熟的 **「16:9 & 9:16 暖棕剧场电影风 + 黑金黑胶风 + 离线 GSAP + MiniMax 先声后画 TTS 引擎 + WOFF2 字体秒级瘦身 + 五合一质检 + 单元测试」** 一键复刻到任意云端或本地电脑。

## 目录结构

```text
vibe-video-kit/
├── setup_cloud.sh                         # Linux 云端一键部署（自动补装 ffmpeg/思源中文字体/Python依赖并跑单测）
├── skills/
│   └── vibe-knowledge-studio/SKILL.md     # 专属融合版 Skill v1.2
├── tools/
│   ├── new_project.py                     # 一键建项（支持 16:9 / 9:16，全量等比缩放顶层与全部子场景时间轴）
│   ├── tts_minimax.py                     # MiniMax 克隆配音「先声后画」引擎（支持 --mix-bgm 与离线 --dry-run）
│   ├── subset_fonts.py                    # 跨平台中文字体探测与几十 KB .woff2 子集打包
│   ├── mix_vibe_audio.py                  # 人声闪避混音 / 纯音乐卡点 + 7 种拟物音效（支持 assets/sfx/*.wav 真实采样覆盖）
│   ├── qa_check.py                        # 成片 5 合 1 自动质检（流规格/0错误解码/LUFS响度/死帧检测/2x2接触表）
│   ├── minimax_defaults.json              # MiniMax 黄金克隆音色参数（不含密钥）
│   ├── vendor/gsap.min.js                 # 本地离线 GSAP 3.15 动画引擎（100% 零外网 CDN 依赖）
│   └── assets/
│       ├── vibe-bgm.m4a                   # 112.9 BPM 默认卡点 BGM（MIT 开源）
│       └── vibe-bgm.json                  # 节拍网格数据（t0=0.1176s, beat=0.53142s）
├── components/
│   └── theater_snippets.html              # 可复用剧场组件库（贴胶带纸卡、完整 4 态表情白线小人、3D 螺旋台阶）
├── templates/
│   ├── theater-cinema/                    # 16:9 横屏（1920x1080）暖棕剧场电影风（默认首选）
│   ├── theater-vertical/                  # 9:16 竖屏（1080x1920）暖棕剧场电影风（抖音底部按钮安全避让版）
│   └── blackgold-vinyl/                   # 16:9 横屏（1920x1080）黑金黑胶风
└── tests/
    └── test_toolkit.py                    # 全链路 unittest 自动化测试套件
```

## 快速上手

```bash
# 1. 运行全量单元测试自检
python -m unittest discover -s tests -v

# 2. 一键新建 16:9 或 9:16 项目（自动同步全场景时长、离线 GSAP、BGM 与 WOFF2 字体）
python tools/new_project.py --name loss-aversion --style theater --duration 24.0
python tools/new_project.py --name short-hook --style theater-9x16 --duration 18.0

# 3. （可选）使用 MiniMax 先声后画生成配音 + 自动闪避 BGM + timeline.json（无密钥可用 --dry-run）
python tools/tts_minimax.py --script segments.json --out-dir ./vibe-loss-aversion --mix-bgm

# 4. 每次修改 HTML 文案后重打包轻量字体，抽帧审查并渲染成片 + 自动质检
python tools/subset_fonts.py --project ./vibe-loss-aversion/hf
cd ./vibe-loss-aversion/hf && npx hyperframes snapshot --frames 4
npx hyperframes render --output ../final.mp4 --fps 30
python ../../tools/qa_check.py --video ../final.mp4
```
