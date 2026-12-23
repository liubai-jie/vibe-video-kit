"""Vibe 知识大赏一键新建工程脚手架 v1.2（Windows 与 Linux 云端通用）。

功能：
1. 在目标目录创建独立项目 vibe-<name>/（含 hf/、audio/、facts.md）。
2. 支持 3 套开箱即用模板：
   - theater       : 16:9 横屏（1920x1080）暖棕剧场电影风（默认首选）
   - theater-9x16  : 9:16 竖屏（1080x1920）暖棕剧场电影风（抖音/视频号竖屏避让版）
   - blackgold     : 16:9 横屏（1920x1080）黑金黑胶节拍卡点风
3. 全量时间轴等比缩放：指定 --duration 时，不仅更新顶层 #root，还自动按比例重算所有子场景 scene1..N 的
   data-start / data-duration（首尾无缝闭合），并同步更新 overlay、overlay.html 进度补间与 <audio> 时长！
4. 自动打包离线本地 gsap.min.js（assets/js/gsap.min.js），100% 零外网 CDN 依赖。
5. 自动生成 112.9 BPM 卡点音乐母带与跨平台轻量 WOFF2 中文字体子集。

用法：
  python new_project.py --name loss-aversion --style theater --duration 24.0
  python new_project.py --name vertical-hook --style theater-9x16 --duration 18.0
"""
import argparse
import os
import re
import shutil
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
KIT_ROOT = TOOLS_DIR.parent
VENDOR_GSAP = TOOLS_DIR / "vendor" / "gsap.min.js"
sys.path.insert(0, str(TOOLS_DIR))

from mix_vibe_audio import render_bgm_only
from subset_fonts import subset_for_project

STYLE_MAP = {
    "theater": "theater-cinema",
    "theater-9x16": "theater-vertical",
    "blackgold": "blackgold-vinyl",
}


def default_workspace_root() -> Path:
    if os.name == "nt" and Path(r"D:\AI-Video").exists():
        return Path(r"D:\AI-Video")
    return Path.home() / "ai-video" / "projects"


def _set_attr(tag: str, attr: str, val: str) -> str:
    return re.sub(rf'({attr}=")[0-9.]+(")', rf"\g<1>{val}\2", tag, count=1)


def rescale_composition_timeline(hf_dir: Path, new_dur: float) -> dict:
    """等比缩放 index.html 顶层 #root、全部子场景 scene1..N、overlay、<audio> 及 overlay.html 内部补间时长。"""
    idx_path = hf_dir / "index.html"
    html = idx_path.read_text(encoding="utf-8")

    m_root = re.search(r'<div[^>]*id="root"[^>]*data-duration="([0-9.]+)"[^>]*>', html)
    if not m_root:
        raise ValueError(f"在 {idx_path} 中未找到 #root 的 data-duration")
    orig_dur = float(m_root.group(1))
    scale = new_dur / orig_dur if orig_dur > 0 else 1.0

    # 1. 更新顶层 #root、#overlay 与 <audio> 的全片总时长
    def replace_full_span(match: re.Match) -> str:
        return _set_attr(match.group(0), "data-duration", f"{new_dur:.2f}")

    html = re.sub(r'<div[^>]*id="root"[^>]*>', replace_full_span, html, count=1)
    html = re.sub(r'<div[^>]*id="overlay"[^>]*>', replace_full_span, html, count=1)
    html = re.sub(r'<audio[^>]*>', replace_full_span, html, count=1)

    # 2. 提取所有顺序子场景 id="scene1..N" 并按比例无缝缩放，确保最后一场精确收尾在 new_dur
    scene_pattern = re.compile(r'<div[^>]*id="scene\d+"[^>]*>')
    scene_tags = list(scene_pattern.finditer(html))
    rescaled_scenes: list[tuple[str, float, float]] = []

    if scene_tags:
        orig_bounds: list[tuple[float, float]] = []
        for m in scene_tags:
            tag = m.group(0)
            st = float(re.search(r'data-start="([0-9.]+)"', tag).group(1))
            du = float(re.search(r'data-duration="([0-9.]+)"', tag).group(1))
            orig_bounds.append((st, du))

        cursor = 0.0
        replacements: list[tuple[str, str]] = []
        for i, (m, (st, du)) in enumerate(zip(scene_tags, orig_bounds)):
            tag = m.group(0)
            sc_id = re.search(r'id="(scene\d+)"', tag).group(1)
            new_st = 0.0 if i == 0 else cursor
            if i == len(scene_tags) - 1:
                new_du = round(max(0.10, new_dur - new_st), 2)
            else:
                new_end = round((st + du) * scale, 2)
                new_du = round(max(0.10, new_end - new_st), 2)
            cursor = round(new_st + new_du, 2)

            new_tag = _set_attr(tag, "data-start", f"{new_st:.2f}")
            new_tag = _set_attr(new_tag, "data-duration", f"{new_du:.2f}")
            replacements.append((tag, new_tag))
            rescaled_scenes.append((sc_id, new_st, new_du))

        for old_tag, new_tag in replacements:
            html = html.replace(old_tag, new_tag, 1)

    idx_path.write_text(html, encoding="utf-8")

    # 3. 同步更新 compositions/overlay.html 中的 TOTAL_DUR 常量（驱动节拍循环次数、体积光呼吸周期与粒子漂移）
    ov_path = hf_dir / "compositions" / "overlay.html"
    if ov_path.is_file():
        ov_txt = ov_path.read_text(encoding="utf-8")
        ov_txt = re.sub(r"(const\s+TOTAL_DUR\s*=\s*)[0-9.]+(\s*;)", rf"\g<1>{new_dur:.2f}\2", ov_txt)
        for cand in {f"{orig_dur:.2f}", f"{orig_dur:.1f}", str(int(orig_dur)) if orig_dur.is_integer() else ""}:
            if cand:
                ov_txt = re.sub(rf"(duration:\s*){re.escape(cand)}(\b)", rf"\g<1>{new_dur:.2f}\2", ov_txt)
        ov_path.write_text(ov_txt, encoding="utf-8")

    return {"orig_duration": orig_dur, "new_duration": round(new_dur, 2), "scenes": rescaled_scenes}


def create_project(name: str, style: str = "theater", duration: float = 15.90, base_dir: Path | None = None) -> Path:
    """编程接口：一键创建完整的 HyperFrames 工程并返回项目根目录。"""
    root_base = (base_dir or default_workspace_root()).resolve()
    slug = name if name.startswith("vibe-") else f"vibe-{name}"
    proj_dir = root_base / slug
    hf_dir = proj_dir / "hf"
    tpl_name = STYLE_MAP[style]
    tpl_dir = KIT_ROOT / "templates" / tpl_name

    if not tpl_dir.is_dir():
        raise FileNotFoundError(f"找不到模板目录: {tpl_dir}")
    if hf_dir.exists():
        raise FileExistsError(f"目标工程已存在，拒绝覆盖历史项目: {hf_dir}")

    proj_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(tpl_dir, hf_dir)
    (hf_dir / "assets" / "audio").mkdir(parents=True, exist_ok=True)
    (hf_dir / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    (hf_dir / "assets" / "js").mkdir(parents=True, exist_ok=True)
    (proj_dir / "audio").mkdir(parents=True, exist_ok=True)

    # 1. 拷贝离线本地 GSAP 库，彻底消除外网 CDN 依赖
    if not VENDOR_GSAP.is_file():
        raise FileNotFoundError(f"缺少离线 GSAP 库: {VENDOR_GSAP}")
    shutil.copy2(VENDOR_GSAP, hf_dir / "assets" / "js" / "gsap.min.js")

    # 2. 生成 facts.md 事实核对台账模板
    facts_md = proj_dir / "facts.md"
    if not facts_md.exists():
        facts_md.write_text(
            f"# 事实台账 · {slug}\n\n"
            "| 屏幕上的说法 / 数字 | 权威出处（论文 / 书籍 / 年份） | 备注（真实数据 vs 流行示意图） |\n"
            "|---|---|---|\n"
            "| 示例：待填入核心数据 | Author (Year), Journal | 流行模型必须在画面标明「示意图」 |\n",
            encoding="utf-8",
        )

    # 3. 生成指定时长的 112.9 BPM 卡点音乐母带并放入 hf/assets/audio/
    audio_name = "bgm_full.mp3" if style == "blackgold" else "bgm_master.mp3"
    out_wav = proj_dir / "audio" / Path(audio_name).with_suffix(".wav").name
    render_bgm_only(duration=duration, out_wav=out_wav)
    shutil.copy2(out_wav.with_suffix(".mp3"), hf_dir / "assets" / "audio" / audio_name)

    # 4. 全量等比缩放时间轴（#root + 子场景 scene1..N + #overlay + <audio> + overlay.html）
    rescale_composition_timeline(hf_dir, duration)

    # 5. 生成跨平台 WOFF2 中文字体子集
    subset_for_project(hf_dir)
    return proj_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="一键初始化 Vibe 知识大赏新视频工程 v1.2")
    parser.add_argument("--name", required=True, help="项目短名，如 loss-aversion")
    parser.add_argument("--style", choices=list(STYLE_MAP.keys()), default="theater", help="视觉模板（theater=16:9剧场, theater-9x16=9:16竖屏剧场, blackgold=16:9黑金）")
    parser.add_argument("--duration", type=float, default=15.90, help="全片目标总秒数（自动等比缩放所有子场景）")
    parser.add_argument("--base-dir", type=Path, default=default_workspace_root(), help="父级存放目录")
    args = parser.parse_args()

    proj_dir = create_project(args.name, args.style, args.duration, args.base_dir)
    hf_dir = proj_dir / "hf"
    print(f"\n[OK] 新工程初始化完成: {proj_dir}", flush=True)
    print(f"  - 风格模板: {STYLE_MAP[args.style]}", flush=True)
    print(f"  - 抽帧预览: cd \"{hf_dir}\" && npx hyperframes snapshot --frames 4", flush=True)
    print(f"  - 渲染成片: cd \"{hf_dir}\" && npx hyperframes render --output \"{proj_dir / (proj_dir.name + '.mp4')}\" --fps 30", flush=True)


if __name__ == "__main__":
    main()
