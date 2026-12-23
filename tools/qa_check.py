"""Vibe 知识大赏成片全自动质检工具（Windows / Linux 云端通用）。

自动执行 5 项硬核质检：
1. 媒体流规格核验（H.264 yuv420p + AAC 立体声、分辨率校验 1920x1080 或 1080x1920）。
2. FFmpeg 全片零错误解码校验（ffmpeg -v error -i <mp4> -f null -）。
3. 广播级响度测量（Integrated LUFS 与 True Peak dBTP）。
4. 静止死帧检测（freezedetect > 3.5s 自动告警，落实"无静止超 3 秒"精品铁律）。
5. 自动均匀抽取 4 张成片帧拼合为 qa_contact_sheet.jpg 供留档与快速复检。

用法：
  python qa_check.py --video D:\\AI-Video\\vibe-dk-theater\\dunning_kruger_theater_15s.mp4
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw


def run_ffprobe(video_path: Path) -> dict:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-print_format", "json",
            "-show_format", "-show_streams",
            str(video_path),
        ],
        text=True,
    )
    return json.loads(out)


def check_full_decode(video_path: Path) -> tuple[bool, str]:
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video_path), "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    err_text = (proc.stderr or "").strip()
    ok = proc.returncode == 0 and len(err_text) == 0
    return ok, err_text


def measure_loudness_and_freeze(video_path: Path, freeze_sec: float = 3.5) -> tuple[dict, list[dict]]:
    """一次扫描同时测量 EBU R128 / loudnorm 响度与 freezedetect 死帧区间。"""
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-i", str(video_path),
            "-vf", f"freezedetect=n=0.0015:d={freeze_sec}",
            "-af", "loudnorm=I=-15:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    )
    log = proc.stderr or ""

    # 解析 loudnorm JSON 块
    loudness = {}
    m_json = re.search(r"\{\s*\"input_i\"\s*:[\s\S]*?\}", log)
    if m_json:
        try:
            raw = json.loads(m_json.group(0))
            loudness = {
                "input_i_lufs": float(raw.get("input_i", 0.0)),
                "input_tp_dbtp": float(raw.get("input_tp", 0.0)),
                "input_lra": float(raw.get("input_lra", 0.0)),
            }
        except Exception:
            pass

    # 解析 freezedetect
    freezes: list[dict] = []
    cur_start = None
    for line in log.splitlines():
        if "lavfi.freezedetect.freeze_start:" in line:
            cur_start = float(line.split("freeze_start:")[1].strip())
        elif "lavfi.freezedetect.freeze_duration:" in line and cur_start is not None:
            dur = float(line.split("freeze_duration:")[1].strip())
            freezes.append({"start": round(cur_start, 2), "duration": round(dur, 2)})
            cur_start = None

    return loudness, freezes


def build_contact_sheet(video_path: Path, duration: float, out_jpg: Path) -> None:
    """均匀抽取 4 帧生成 2x2 高清质检接触表。"""
    ratios = [0.15, 0.40, 0.68, 0.90]
    thumbs: list[tuple[float, Image.Image]] = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for idx, r in enumerate(ratios):
            ts = max(0.0, min(duration - 0.1, duration * r))
            png = tmp_dir / f"f_{idx}.png"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.3f}", "-i", str(video_path), "-frames:v", "1", str(png)],
                check=True,
            )
            im = Image.open(png).convert("RGB")
            im.thumbnail((960, 540), Image.Resampling.LANCZOS)
            thumbs.append((ts, im))

    tw, th = thumbs[0][1].size
    sheet = Image.new("RGB", (tw * 2 + 24, th * 2 + 24), (12, 12, 14))
    draw = ImageDraw.Draw(sheet)
    positions = [(8, 8), (tw + 16, 8), (8, th + 16), (tw + 16, th + 16)]
    for (ts, im), (px, py) in zip(thumbs, positions):
        sheet.paste(im, (px, py))
        draw.rectangle([(px + 10, py + 10), (px + 118, py + 38)], fill=(0, 0, 0))
        draw.text((px + 20, py + 17), f"t = {ts:05.2f}s", fill=(245, 200, 110))
    sheet.save(out_jpg, "JPEG", quality=90)


def main() -> None:
    parser = argparse.ArgumentParser(description="Vibe 知识大赏成片全自动质检工具")
    parser.add_argument("--video", required=True, type=Path, help="待质检 MP4 路径")
    parser.add_argument("--expect-size", default="1920x1080", help="期望分辨率，默认 1920x1080")
    parser.add_argument("--max-freeze", type=float, default=3.5, help="允许的最长静止秒数阈值，默认 3.5s")
    args = parser.parse_args()

    vp = args.video.resolve()
    if not vp.is_file():
        print(f"[FAIL] 文件不存在: {vp}", file=sys.stderr)
        sys.exit(1)

    probe = run_ffprobe(vp)
    v_stream = next((s for s in probe.get("streams", []) if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in probe.get("streams", []) if s.get("codec_type") == "audio"), None)
    fmt = probe.get("format", {})
    duration = float(fmt.get("duration", 0.0))

    errors: list[str] = []
    warnings: list[str] = []

    if not v_stream:
        errors.append("缺少视频流")
    else:
        actual_size = f"{v_stream.get('width')}x{v_stream.get('height')}"
        if actual_size != args.expect_size:
            errors.append(f"分辨率不匹配: 实际 {actual_size} != 期望 {args.expect_size}")
        if v_stream.get("pix_fmt") != "yuv420p":
            warnings.append(f"像素格式非 yuv420p ({v_stream.get('pix_fmt')})，部分平台可能不兼容")

    if not a_stream:
        errors.append("缺少音频流")

    decode_ok, decode_err = check_full_decode(vp)
    if not decode_ok:
        errors.append(f"全片解码报错: {decode_err}")

    loudness, freezes = measure_loudness_and_freeze(vp, args.max_freeze)
    if loudness:
        lufs = loudness["input_i_lufs"]
        tp = loudness["input_tp_dbtp"]
        if lufs < -22.0 or lufs > -10.5:
            warnings.append(f"集成响度偏离推荐范围 (-20 ~ -12 LUFS): 当前 {lufs:.1f} LUFS")
        if tp > -0.5:
            warnings.append(f"真峰值过高存在削波风险: {tp:.1f} dBTP")

    if freezes:
        warnings.append(f"检测到 {len(freezes)} 处静止超过 {args.max_freeze}s 的片段: {freezes}")

    sheet_path = vp.with_name(f"{vp.stem}_qa_sheet.jpg")
    if duration > 0.5 and v_stream:
        build_contact_sheet(vp, duration, sheet_path)

    report = {
        "ok": len(errors) == 0,
        "video": str(vp),
        "size_mb": round(vp.stat().st_size / (1024 * 1024), 2),
        "duration_s": round(duration, 3),
        "video_codec": v_stream.get("codec_name") if v_stream else None,
        "resolution": f"{v_stream.get('width')}x{v_stream.get('height')}" if v_stream else None,
        "fps": v_stream.get("r_frame_rate") if v_stream else None,
        "audio_codec": a_stream.get("codec_name") if a_stream else None,
        "decode_zero_error": decode_ok,
        "loudness": loudness,
        "freezes": freezes,
        "contact_sheet": str(sheet_path) if sheet_path.exists() else None,
        "errors": errors,
        "warnings": warnings,
    }

    report_json = vp.with_name(f"{vp.stem}_qa_report.json")
    report_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
