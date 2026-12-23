#!/usr/bin/env bash
# 云端（Linux）一键同步 Vibe 知识大赏视频制作环境脚本
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_TOOLS="$HOME/ai-video/tools"
TARGET_FONTS="$TARGET_TOOLS/fonts"
TARGET_SKILL="$HOME/.gemini/config/skills/vibe-knowledge-studio"

echo "=== 1. 同步工具脚本、默认 112.9 BPM BGM 与专属 Skill ==="
mkdir -p "$TARGET_TOOLS/assets" "$TARGET_FONTS" "$TARGET_SKILL"
cp -f "$REPO_DIR/tools/mix_vibe_audio.py" "$TARGET_TOOLS/"
cp -f "$REPO_DIR/tools/minimax_defaults.json" "$TARGET_TOOLS/"
cp -f "$REPO_DIR/tools/assets/vibe-bgm.m4a" "$TARGET_TOOLS/assets/"
cp -f "$REPO_DIR/tools/assets/vibe-bgm.json" "$TARGET_TOOLS/assets/"
cp -f "$REPO_DIR/skills/vibe-knowledge-studio/SKILL.md" "$TARGET_SKILL/SKILL.md"

# 若同时使用 Claude Code，也顺手同步一份
if [ -d "$HOME/.claude" ]; then
  mkdir -p "$HOME/.claude/skills/vibe-knowledge-studio"
  cp -f "$REPO_DIR/skills/vibe-knowledge-studio/SKILL.md" "$HOME/.claude/skills/vibe-knowledge-studio/SKILL.md"
fi

echo "=== 2. 检查/安装开源中文字体（思源宋体 + 思源黑体，防 Linux 方块字）==="
if command -v apt-get >/dev/null 2>&1; then
  if ! fc-list :lang=zh | grep -qi "Noto Serif CJK\|Noto Sans CJK"; then
    sudo apt-get update -qq && sudo apt-get install -y -qq fonts-noto-cjk || true
  fi
fi

# 尝试把系统里的思源宋体/黑体软链到 ~/ai-video/tools/fonts/ 方便 HyperFrames 工程直接引用
SERIF_PATH="$(fc-list :lang=zh file | grep -iE 'NotoSerifCJK|Song' | head -n 1 | cut -d: -f1 || true)"
SANS_PATH="$(fc-list :lang=zh file | grep -iE 'NotoSansCJK|Hei' | head -n 1 | cut -d: -f1 || true)"
[ -n "$SERIF_PATH" ] && ln -sf "$SERIF_PATH" "$TARGET_FONTS/NotoSerifSC.ttc" || true
[ -n "$SANS_PATH" ] && ln -sf "$SANS_PATH" "$TARGET_FONTS/NotoSansSC.ttc" || true

echo "=== 3. 检查 Python / FFmpeg / Node / HyperFrames 依赖 ==="
python3 -c "import PIL, numpy; print('Python OK: PIL', PIL.__version__, 'numpy', numpy.__version__)" || pip install -q pillow numpy
ffmpeg -version | head -n 1
node --version
npx -y hyperframes --version

echo "=== 4. 全部就绪 ==="
echo "工具目录: $TARGET_TOOLS"
echo "Skill 目录: $TARGET_SKILL"
echo "中文字体: $(ls -la "$TARGET_FONTS")"
echo "提示: 若需使用 MiniMax 克隆配音，请确保已配置环境变量 MINIMAX_API_KEY。"
