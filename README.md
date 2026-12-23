# Vibe Video Kit · 全自动深度科普视频工作室（云端/多机一键同步包）

将本地打通的 **「暖棕剧场电影风 + 黑金黑胶风 + 112.9 BPM 卡点混音 + HyperFrames/Pillow 双引擎」** 完整同步到任意云端或新电脑。

## 目录结构

```text
vibe-video-kit/
├── setup_cloud.sh                         # Linux 云端一键环境初始化脚本
├── skills/
│   └── vibe-knowledge-studio/SKILL.md     # 专属融合版 Skill（含 6 大母版、双风格规范与质检铁律）
├── tools/
│   ├── mix_vibe_audio.py                  # 分层 BGM 闪避混音 + 4 种纯代码合成音效（pop/whoosh/slam/chime）
│   ├── minimax_defaults.json              # MiniMax 黄金克隆音色参数（不含密钥）
│   └── assets/
│       ├── vibe-bgm.m4a                   # 112.9 BPM 默认卡点 BGM（MIT 开源自 andyhuo520/vibe-knowledge）
│       └── vibe-bgm.json                  # 节拍网格数据（t0=0.1176s, beat=0.53142s）
└── templates/
    ├── theater-cinema/                    # 16:9 暖棕剧场电影风 HyperFrames 样板源码
    └── blackgold-vinyl/                   # 16:9 黑金黑胶风 HyperFrames 样板源码
```

## 云端一键启用方式

把下面这句话发给云端 Agent 即可：

> 请克隆我的仓库 `<你的 GitHub 仓库地址>`，执行 `bash setup_cloud.sh` 完成环境与中文字体初始化，随后严格按照 `vibe-knowledge-studio` Skill 的规范帮我制作 16:9 暖棕剧场电影风科普视频。

## 安全说明
- 本仓库**不包含任何 API 密钥**（如 `MINIMAX_API_KEY` 请在云端环境变量中单独配置）。
- 本仓库**不包含 Windows 版权字体或大体积 MP4 成片**；`setup_cloud.sh` 会在 Linux 云端自动安装开源免费的 `fonts-noto-cjk`（思源宋体/思源黑体）。
