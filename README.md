# Vibe Video Kit v1.1 · 全自动深度科普视频工作室（Windows / 云端通用同步包）

将打磨成熟的 **「暖棕剧场电影风 + 黑金黑胶风 + 跨平台 WOFF2 字体秒级子集化 + 7 种拟物音效混音 + 全自动成片质检」** 一键复刻到任意云端或本地电脑。

## 目录结构

```text
vibe-video-kit/
├── setup_cloud.sh                         # Linux 云端一键环境、依赖与中文字体部署脚本
├── skills/
│   └── vibe-knowledge-studio/SKILL.md     # 专属融合版 Skill v1.1
├── tools/
│   ├── new_project.py                     # 一键新建独立项目（自动拷模板、裁 BGM、打包轻量 WOFF2 字体）
│   ├── subset_fonts.py                    # 跨平台中文字体探测与几十 KB .woff2 子集打包（消除 2MB 编译警告）
│   ├── mix_vibe_audio.py                  # 人声闪避混音 / 纯音乐卡点 + 7 种代码合成拟物音效
│   ├── qa_check.py                        # 成片 5 合 1 自动质检（流规格/0错误解码/LUFS响度/死帧检测/2x2接触表）
│   ├── minimax_defaults.json              # MiniMax 黄金克隆音色参数（不含密钥）
│   └── assets/
│       ├── vibe-bgm.m4a                   # 112.9 BPM 默认卡点 BGM（MIT 开源）
│       └── vibe-bgm.json                  # 节拍网格数据（t0=0.1176s, beat=0.53142s）
├── components/
│   └── theater_snippets.html              # 可复用剧场组件库（贴胶带纸卡、4 态白线小人、3D 螺旋台阶、无框字幕）
└── templates/
    ├── theater-cinema/                    # 16:9 暖棕剧场电影风样板源码（默认首选）
    └── blackgold-vinyl/                   # 16:9 黑金黑胶风样板源码
```

## 快速上手（3 步出片）

```bash
# 1. 一键建项（自动生成独立目录、facts.md、112.9 BPM 音轨与轻量 WOFF2 字体）
python tools/new_project.py --name loss-aversion --style theater --duration 15.9

# 2. 修改 HTML 动画文案后，每次更新文字跑一次秒级字体子集化，随后抽帧审查 & 渲染
python tools/subset_fonts.py --project <项目>/hf
cd <项目>/hf && npx hyperframes snapshot --frames 4
npx hyperframes render --output ../final.mp4 --fps 30

# 3. 全自动成片质检（输出 JSON 报告 + 2x2 抽帧接触表）
python tools/qa_check.py --video ../final.mp4
```

## 7 种内置纯代码拟物音效（`--sfx sfx.json`）
- `paper`（纸张摊开摩擦声）、`pen`（红笔两笔划叉/圈注声）、`tick`（机械钟表滴答声）
- `pop`（轻巧气泡）、`whoosh`（空间拉远/转场）、`slam`（重音砸出）、`chime`（金句风铃）
