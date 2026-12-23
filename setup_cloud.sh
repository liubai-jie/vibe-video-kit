#!/usr/bin/env bash
# 云端（Linux）一键同步 Vibe 知识大赏视频制作环境脚本 v1.1
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_ROOT="$HOME/ai-video"
TARGET_TOOLS="$TARGET_ROOT/tools"
TARGET_FONTS="$TARGET_TOOLS/fonts"
TARGET_SKILL="$HOME/.gemini/config/skills/vibe-knowledge-studio"

echo "=== 1. 同步 v1.1 全套工具、组件库、模板与专属 Skill ==="
mkdir -p "$TARGET_TOOLS/assets" "$TARGET_FONTS" "$TARGET_SKILL" "$TARGET_ROOT/templates" "$TARGET_ROOT/components"
cp -f "$REPO_DIR"/tools/*.py "$TARGET_TOOLS/"
cp -f "$REPO_DIR/tools/minimax_defaults.json" "$TARGET_TOOLS/"
cp -f "$REPO_DIR/tools/assets/vibe-bgm.m4a" "$TARGET_TOOLS/assets/"
cp -f "$REPO_DIR/tools/assets/vibe-bgm.json" "$TARGET_TOOLS/assets/"
cp -rf "$REPO_DIR/templates/"* "$TARGET_ROOT/templates/"
cp -rf "$REPO_DIR/components/"* "$TARGET_ROOT/components/"
cp -f "$REPO_DIR/skills/vibe-knowledge-studio/SKILL.md" "$TARGET_SKILL/SKILL.md"

if [ -d "$HOME/.claude" ]; then
  mkdir -p "$HOME/.claude/skills/vibe-knowledge-studio"
  cp -f "$REPO_DIR/skills/vibe-knowledge-studio/SKILL.md" "$HOME/.claude/skills/vibe-knowledge-studio/SKILL.md"
fi

echo "=== 2. 检查/安装开源中文字体（思源宋体 + 思源黑体）==="
if command -v apt-get >/dev/null 2>&1; then
  if ! fc-list :lang=zh | grep -qi "Noto Serif CJK\|Noto Sans CJK"; then
    sudo apt-get update -qq && sudo apt-get install -y -qq fonts-noto-cjk || true
  fi
fi

SERIF_PATH="$(fc-list :lang=zh file | grep -iE 'NotoSerifCJK|Song' | head -n 1 | cut -d: -f1 || true)"
SANS_PATH="$(fc-list :lang=zh file | grep -iE 'NotoSansCJK|Hei' | head -n 1 | cut -d: -f1 || true)"
[ -n "$SERIF_PATH" ] && ln -sf "$SERIF_PATH" "$TARGET_FONTS/NotoSerifSC.ttc" || true
[ -n "$SANS_PATH" ] && ln -sf "$SANS_PATH" "$TARGET_FONTS/NotoSansSC.ttc" || true

echo "=== 3. 检查并安装 Python 依赖 (pillow, numpy, fonttools, brotli) ==="
python3 -c "import PIL, numpy, fontTools, brotli" 2>/dev/null || pip install -q pillow numpy fonttools brotli
python3 -c "import PIL, numpy, fontTools; print('Python OK: PIL', PIL.__version__, 'fontTools', fontTools.__version__)"
ffmpeg -version | head -n 1
node --version
npx -y hyperframes --version

echo "=== 4. Vibe Video Kit v1.1 全部就绪 ==="
echo "一键建项示例: python3 $TARGET_TOOLS/new_project.py --name demo --style theater --duration 15.9"
echo "字体重打包  : python3 $TARGET_TOOLS/subset_fonts.py --project <hf_dir>"
echo "成片自动质检: python3 $TARGET_TOOLS/qa_check.py --video <output.mp4>"
