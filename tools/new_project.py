"""Vibe 知识大赏一键新建工程脚手架（Windows 与 Linux 云端通用）。

功能：
1. 在目标目录创建独立项目 vibe-<name>/（含 hf/、audio/、facts.md）。
2. 复制选定爆款模板（theater = 暖棕剧场电影风 [默认]，blackgold = 黑金黑胶风）。
3. 自动按指定秒数裁剪 112.9 BPM 默认卡点 BGM（含广播级响度与淡入淡出）放入 hf/assets/audio/。
4. 自动执行 subset_fonts.py 生成跨平台轻量化中文字体子集（serif-sub.woff2 / sans-sub.woff2）。

用法：
  python new_project.py --name loss-aversion --style theater --duration 15.9
"""
import argparse
import os
import re
import shutil
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
KIT_ROOT = TOOLS_DIR.parent
sys.path.insert(0, str(TOOLS_DIR))

from mix_vibe_audio import render_bgm_only
from subset_fonts import subset_for_project


def default_workspace_root() -> Path:
    if os.name == "nt" and Path(r"D:\AI-Video").exists():
        return Path(r"D:\AI-Video")
    return Path.home() / "ai-video" / "projects"


def main() -> None:
    parser = argparse.ArgumentParser(description="一键初始化 Vibe 知识大赏新视频工程")
    parser.add_argument("--name", required=True, help="项目短名，如 loss-aversion（自动生成 vibe-loss-aversion 目录）")
    parser.add_argument("--style", choices=["theater", "blackgold"], default="theater", help="视觉模板风格（默认 theater 暖棕剧场电影风）")
    parser.add_argument("--duration", type=float, default=15.90, help="初始时间轴总秒数")
    parser.add_argument("--base-dir", type=Path, default=default_workspace_root(), help="父级存放目录")
    args = parser.parse_args()

    slug = args.name if args.name.startswith("vibe-") else f"vibe-{args.name}"
    proj_dir = args.base_dir.resolve() / slug
    hf_dir = proj_dir / "hf"
    tpl_name = "theater-cinema" if args.style == "theater" else "blackgold-vinyl"
    tpl_dir = KIT_ROOT / "templates" / tpl_name

    if not tpl_dir.is_dir():
        raise FileNotFoundError(f"找不到模板目录: {tpl_dir}")

    proj_dir.mkdir(parents=True, exist_ok=True)
    if hf_dir.exists():
        raise FileExistsError(f"目标工程已存在，拒绝覆盖历史项目: {hf_dir}")

    shutil.copytree(tpl_dir, hf_dir)
    (hf_dir / "assets" / "audio").mkdir(parents=True, exist_ok=True)
    (hf_dir / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    (proj_dir / "audio").mkdir(parents=True, exist_ok=True)

    # 1. 生成 facts.md 事实核对台账模板
    facts_md = proj_dir / "facts.md"
    if not facts_md.exists():
        facts_md.write_text(
            f"# 事实台账 · {slug}\n\n"
            "| 屏幕上的说法 / 数字 | 权威出处（论文 / 书籍 / 年份） | 备注（真实数据 vs 流行示意图） |\n"
            "|---|---|---|\n"
            "| 示例：待填入核心数据 | Author (Year), Journal | 流行模型必须在画面标明「示意图」 |\n",
            encoding="utf-8",
        )

    # 2. 生成指定时长的 112.9 BPM 卡点音乐母带并放入 hf/assets/audio/
    audio_name = "bgm_master.mp3" if args.style == "theater" else "bgm_full.mp3"
    out_wav = proj_dir / "audio" / Path(audio_name).with_suffix(".wav").name
    render_bgm_only(duration=args.duration, out_wav=out_wav)
    shutil.copy2(out_wav.with_suffix(".mp3"), hf_dir / "assets" / "audio" / audio_name)

    # 3. 同步调整 index.html 中的总时长（若用户指定了不同于模板默认的时长）
    idx_html = hf_dir / "index.html"
    html_txt = idx_html.read_text(encoding="utf-8")
    html_txt = re.sub(
        r'(<div[^>]*id="root"[^>]*data-duration=")[0-9.]+(")',
        rf"\g<1>{args.duration:.2f}\2",
        html_txt,
        count=1,
    )
    idx_html.write_text(html_txt, encoding="utf-8")

    # 4. 生成跨平台 WOFF2 中文字体子集
    subset_for_project(hf_dir)

    print(f"\n[OK] 新工程初始化完成: {proj_dir}", flush=True)
    print(f"  - 风格模板: {tpl_name}", flush=True)
    print(f"  - 事实台账: {facts_md}", flush=True)
    print(f"  - 抽帧预览: cd \"{hf_dir}\" && npx hyperframes snapshot --frames 4", flush=True)
    print(f"  - 渲染成片: cd \"{hf_dir}\" && npx hyperframes render --output \"{proj_dir / (slug + '.mp4')}\" --fps 30", flush=True)


if __name__ == "__main__":
    main()
