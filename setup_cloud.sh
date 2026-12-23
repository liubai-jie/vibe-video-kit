#!/usr/bin/env bash
# 云端（Linux）一键同步 Vibe 知识大赏视频制作环境脚本 v1.2
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_ROOT="$HOME/ai-video"
TARGET_TOOLS="$TARGET_ROOT/tools"
TARGET_FONTS="$TARGET_TOOLS/fonts"
TARGET_SKILL="$HOME/.gemini/config/skills/vibe-knowledge-studio"

apt_install() {
  if command -v apt-get >/dev/null 2>&1; then
    if [ "$(id -u)" -eq 0 ]; then
      DEBIAN_FRONTEND=noninteractive apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "$@"
    elif command -v sudo >/dev/null 2>&1; then
      sudo DEBIAN_FRONTEND=noninteractive apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "$@"
    fi
  fi
}

echo "=== 1. 检查并自动补装系统依赖 (ffmpeg, fontconfig, 思源中文字体) ==="
MISSING_PKGS=()
command -v ffmpeg >/dev/null 2>&1 || MISSING_PKGS+=("ffmpeg")
command -v fc-list >/dev/null 2>&1 || MISSING_PKGS+=("fontconfig")
if ! command -v fc-list >/dev/null 2>&1 || ! fc-list :lang=zh 2>/dev/null | grep -qi "Noto"; then
  MISSING_PKGS+=("fonts-noto-cjk")
fi
if [ "${#MISSING_PKGS[@]}" -gt 0 ]; then
  echo "正在通过 apt-get 补装: ${MISSING_PKGS[*]}"
  apt_install "${MISSING_PKGS[@]}" || true
fi

echo "=== 2. 同步 v1.2 全套工具、离线 GSAP、模板、组件库与专属 Skill ==="
mkdir -p "$TARGET_TOOLS/assets" "$TARGET_TOOLS/vendor" "$TARGET_FONTS" "$TARGET_SKILL" "$TARGET_ROOT/templates" "$TARGET_ROOT/components"
cp -f "$REPO_DIR"/tools/*.py "$TARGET_TOOLS/"
cp -f "$REPO_DIR/tools/minimax_defaults.json" "$TARGET_TOOLS/"
cp -f "$REPO_DIR/tools/vendor/gsap.min.js" "$TARGET_TOOLS/vendor/"
cp -f "$REPO_DIR/tools/assets/vibe-bgm.m4a" "$TARGET_TOOLS/assets/"
cp -f "$REPO_DIR/tools/assets/vibe-bgm.json" "$TARGET_TOOLS/assets/"
if [ -d "$REPO_DIR/tools/assets/sfx" ]; then
  cp -rf "$REPO_DIR/tools/assets/sfx" "$TARGET_TOOLS/assets/"
fi
cp -rf "$REPO_DIR/templates/"* "$TARGET_ROOT/templates/"
cp -rf "$REPO_DIR/components/"* "$TARGET_ROOT/components/"
cp -f "$REPO_DIR/skills/vibe-knowledge-studio/SKILL.md" "$TARGET_SKILL/SKILL.md"

if [ -d "$HOME/.claude" ]; then
  mkdir -p "$HOME/.claude/skills/vibe-knowledge-studio"
  cp -f "$REPO_DIR/skills/vibe-knowledge-studio/SKILL.md" "$HOME/.claude/skills/vibe-knowledge-studio/SKILL.md"
fi

SERIF_PATH="$(fc-list :lang=zh file 2>/dev/null | grep -iE 'NotoSerifCJK|Song' | head -n 1 | cut -d: -f1 || true)"
SANS_PATH="$(fc-list :lang=zh file 2>/dev/null | grep -iE 'NotoSansCJK|Hei' | head -n 1 | cut -d: -f1 || true)"
[ -n "$SERIF_PATH" ] && ln -sf "$SERIF_PATH" "$TARGET_FONTS/NotoSerifSC.ttc" || true
[ -n "$SANS_PATH" ] && ln -sf "$SANS_PATH" "$TARGET_FONTS/NotoSansSC.ttc" || true

echo "=== 3. 检查并安装 Python 依赖 (pillow, numpy, fonttools, brotli) ==="
python3 -c "import PIL, numpy, fontTools, brotli" 2>/dev/null || pip install -q pillow numpy fonttools brotli
python3 -c "import PIL, numpy, fontTools; print('Python OK: PIL', PIL.__version__, 'fontTools', fontTools.__version__)"
ffmpeg -version | head -n 1
node --version
npx -y hyperframes --version

echo "=== 4. 运行自动化单元测试验证环境 ==="
python3 -m unittest discover -s "$REPO_DIR/tests" -v

echo "=== 5. Vibe Video Kit v1.2 全部就绪 ==="
