"""Vibe 知识大赏本地音频分层混音器 v1.1（Windows 与 Linux 云端通用，零外部付费依赖）。

功能：
1. 有人声模式（--voice）：读取人声母带，按时长裁剪循环 112.9 BPM 默认 BGM，FFmpeg sidechaincompress 自动闪避压低 ~12dB。
2. 纯音乐卡点模式（--bgm-only --duration <秒>）：专为暖棕剧场风 / 黑金黑胶风无人声卡点短片一键生成带音效的广播级母带。
3. 内置 7 种纯代码合成高质感音效（建议全片 <= 8 个）：
   - pop    : 轻巧气泡弹出音（标签/卡片出现）
   - whoosh : 空气扫频转场音（镜头拉远/坍缩）
   - slam   : 低频重音冲击（核心数据/反转砸出）
   - chime  : 清澈泛音风铃（金句/结尾回问）
   - paper  : 拟物纸张摊开摩擦声（暖米白考卷/纸卡登场）
   - pen    : 拟物红笔刷刷划叉/圈注声（两笔急促沙沙声）
   - tick   : 清脆机械钟表擒纵滴答声（时间/倒计时节拍）

用法示例：
  python mix_vibe_audio.py --voice narration.wav --out mixed.wav --sfx sfx.json
  python mix_vibe_audio.py --bgm-only --duration 15.9 --out bgm_master.wav --sfx sfx.json
"""
import argparse
import json
import math
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

DEFAULT_BGM = Path(__file__).resolve().parent / "assets" / "vibe-bgm.m4a"
CUSTOM_SFX_DIR = Path(__file__).resolve().parent / "assets" / "sfx"
SAMPLE_RATE = 48000


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def synth_sfx_wav(kind: str, out_wav: Path) -> None:
    """优先使用 tools/assets/sfx/<kind>.wav 真实采样；若无采样则回退至纯 Python 拟物合成音效。"""
    custom_file = CUSTOM_SFX_DIR / f"{kind}.wav"
    if custom_file.is_file():
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(custom_file), "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)],
            check=True,
        )
        return

    sr = SAMPLE_RATE
    samples: list[float] = []
    state = 2463534242

    def next_noise() -> float:
        nonlocal state
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        return (state / 0x7FFFFFFF) * 2.0 - 1.0

    if kind == "pop":
        dur = 0.14
        for i in range(int(sr * dur)):
            t = i / sr
            freq = 320.0 + 480.0 * math.exp(-t * 28.0)
            env = math.exp(-t * 32.0) * min(1.0, t / 0.008)
            samples.append(0.45 * env * math.sin(2 * math.pi * freq * t))

    elif kind == "chime":
        dur = 0.55
        for i in range(int(sr * dur)):
            t = i / sr
            env = math.exp(-t * 7.5) * min(1.0, t / 0.01)
            val = (
                0.55 * math.sin(2 * math.pi * 880.0 * t)
                + 0.30 * math.sin(2 * math.pi * 1318.5 * t)
                + 0.15 * math.sin(2 * math.pi * 1760.0 * t)
            )
            samples.append(0.35 * env * val)

    elif kind == "slam":
        dur = 0.42
        for i in range(int(sr * dur)):
            t = i / sr
            freq = 135.0 * math.exp(-t * 9.5) + 38.0
            env = math.exp(-t * 8.5) * min(1.0, t / 0.005)
            samples.append(0.68 * env * math.sin(2 * math.pi * freq * t))

    elif kind == "paper":
        # 拟物纸张翻动声：高通脆感摩擦噪声 + 柔和双峰包络
        dur = 0.28
        prev = 0.0
        lp = 0.0
        for i in range(int(sr * dur)):
            t = i / sr
            raw = next_noise()
            hp = raw - 0.86 * prev
            prev = raw
            lp = 0.65 * lp + 0.35 * hp
            env = (math.sin(math.pi * min(1.0, t / dur)) ** 1.4) * (0.75 + 0.25 * math.sin(2 * math.pi * 14.0 * t))
            samples.append(0.42 * env * lp)

    elif kind == "pen":
        # 拟物红笔划叉/画圈声：两笔急促高频纸面沙沙声
        dur = 0.24
        prev = 0.0
        for i in range(int(sr * dur)):
            t = i / sr
            raw = next_noise()
            hp = raw - 0.90 * prev
            prev = raw
            stroke1 = math.exp(-((t - 0.055) / 0.032) ** 2)
            stroke2 = 0.88 * math.exp(-((t - 0.155) / 0.038) ** 2)
            resin = 0.25 * math.sin(2 * math.pi * (1900.0 + 400.0 * stroke1) * t)
            samples.append(0.38 * (stroke1 + stroke2) * (0.78 * hp + resin))

    elif kind == "tick":
        # 清脆机械钟表擒纵滴答声
        dur = 0.075
        for i in range(int(sr * dur)):
            t = i / sr
            env = math.exp(-t * 95.0) * min(1.0, t / 0.0015)
            click = 0.6 * math.sin(2 * math.pi * 2450.0 * t) + 0.4 * math.sin(2 * math.pi * 4180.0 * t)
            samples.append(0.45 * env * click)

    else:  # whoosh
        dur = 0.36
        for i in range(int(sr * dur)):
            t = i / sr
            noise = next_noise()
            env = math.sin(math.pi * (t / dur)) ** 1.6
            sweep = math.sin(2 * math.pi * (240.0 + 900.0 * (t / dur)) * t)
            samples.append(0.28 * env * (0.55 * noise + 0.45 * sweep))

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for s in samples:
            v = max(-32767, min(32767, int(s * 32767)))
            frames.extend(struct.pack("<hh", v, v))
        wf.writeframes(bytes(frames))


def render_bgm_only(
    duration: float,
    out_wav: Path,
    bgm_path: Path = DEFAULT_BGM,
    sfx_cues: list[dict] | None = None,
) -> None:
    """生成纯音乐卡点 + 可选拟物音效的广播级母带（无人声模式，-14.5 LUFS）。"""
    fade_out_dur = min(2.0, max(0.5, duration * 0.12))
    fade_out_st = max(0.0, duration - fade_out_dur)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        bgm_cut = tmp_dir / "bgm_cut.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-stream_loop", "-1", "-i", str(bgm_path),
                "-t", f"{duration:.3f}",
                "-af", f"afade=t=in:st=0:d=0.20,afade=t=out:st={fade_out_st:.3f}:d={fade_out_dur:.3f}",
                "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
                str(bgm_cut),
            ],
            check=True,
        )

        inputs = ["-i", str(bgm_cut)]
        filter_parts: list[str] = []
        mix_labels = ["[0:a]"]

        if sfx_cues:
            for idx, cue in enumerate(sfx_cues[:8]):
                kind = cue.get("kind", "pop")
                at_ms = max(0, int(round(float(cue.get("at", 0.0)) * 1000)))
                gain = float(cue.get("gain_db", -5.5))
                sfx_wav = tmp_dir / f"sfx_{idx}_{kind}.wav"
                synth_sfx_wav(kind, sfx_wav)
                inp_idx = len(inputs) // 2
                inputs.extend(["-i", str(sfx_wav)])
                lbl = f"[s{idx}]"
                filter_parts.append(f"[{inp_idx}:a]volume={gain}dB,adelay={at_ms}|{at_ms}{lbl}")
                mix_labels.append(lbl)

        filter_parts.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,"
            f"loudnorm=I=-14.5:TP=-1.5:LRA=11[outa]"
        )

        out_wav.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                *inputs,
                "-filter_complex", ";".join(filter_parts),
                "-map", "[outa]",
                "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )

        out_mp3 = out_wav.with_suffix(".mp3")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(out_wav), "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3)],
            check=True,
        )
    print(f"纯音乐卡点母带完成: {out_wav} (+ {out_mp3.name}) | 总时长 {duration:.2f}s", flush=True)


def mix_audio(
    voice_path: Path,
    out_wav: Path,
    bgm_path: Path = DEFAULT_BGM,
    tail: float = 0.0,
    bgm_db: float = -12.0,
    sfx_cues: list[dict] | None = None,
) -> None:
    """将人声、按片长裁剪的 BGM 与可选音效混合，输出广播级响度母带（-15 LUFS）。"""
    voice_dur = probe_duration(voice_path)
    total_dur = voice_dur + max(0.0, tail)
    fade_out_start = max(0.0, total_dur - 1.8)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        vo_clean = tmp_dir / "vo_clean.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(voice_path),
                "-af", f"highpass=f=80,apad=pad_dur={max(0.0, tail):.3f},atrim=0:{total_dur:.3f},loudnorm=I=-16:TP=-1.5:LRA=11",
                "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
                str(vo_clean),
            ],
            check=True,
        )

        bgm_fit = tmp_dir / "bgm_fit.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-stream_loop", "-1", "-i", str(bgm_path),
                "-t", f"{total_dur:.3f}",
                "-af", f"volume={bgm_db}dB,afade=t=in:st=0:d=0.35,afade=t=out:st={fade_out_start:.3f}:d=1.8",
                "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
                str(bgm_fit),
            ],
            check=True,
        )

        inputs = ["-i", str(vo_clean), "-i", str(bgm_fit)]
        filter_parts = [
            "[0:a]asplit=2[vo_main][vo_sc]",
            "[1:a][vo_sc]sidechaincompress=threshold=0.025:ratio=6:attack=15:release=260[bgm_ducked]",
        ]
        mix_labels = ["[vo_main]", "[bgm_ducked]"]

        if sfx_cues:
            for idx, cue in enumerate(sfx_cues[:8]):
                kind = cue.get("kind", "pop")
                at_ms = max(0, int(round(float(cue.get("at", 0.0)) * 1000)))
                gain = float(cue.get("gain_db", -4.0))
                sfx_wav = tmp_dir / f"sfx_{idx}_{kind}.wav"
                synth_sfx_wav(kind, sfx_wav)
                inp_idx = len(inputs) // 2
                inputs.extend(["-i", str(sfx_wav)])
                lbl = f"[sfx{idx}]"
                filter_parts.append(f"[{inp_idx}:a]volume={gain}dB,adelay={at_ms}|{at_ms}{lbl}")
                mix_labels.append(lbl)

        n_mix = len(mix_labels)
        filter_parts.append(
            f"{''.join(mix_labels)}amix=inputs={n_mix}:duration=first:dropout_transition=0:normalize=0,"
            f"loudnorm=I=-15:TP=-1.5:LRA=11[outa]"
        )

        out_wav.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                *inputs,
                "-filter_complex", ";".join(filter_parts),
                "-map", "[outa]",
                "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )

        out_mp3 = out_wav.with_suffix(".mp3")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(out_wav), "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3)],
            check=True,
        )
    print(f"分层混音完成: {out_wav} (+ {out_mp3.name}) | 总时长 {total_dur:.2f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Vibe 知识大赏分层音频混音器 v1.1")
    parser.add_argument("--voice", type=Path, default=None, help="纯净人声母带路径（有人声模式必填）")
    parser.add_argument("--bgm-only", action="store_true", help="无人声纯音乐卡点模式")
    parser.add_argument("--duration", type=float, default=15.9, help="纯音乐卡点模式总秒数")
    parser.add_argument("--out", required=True, type=Path, help="输出 WAV 路径（自动同步输出同名 .mp3）")
    parser.add_argument("--bgm", type=Path, default=DEFAULT_BGM, help="BGM 路径（默认 112.9 BPM vibe-bgm.m4a）")
    parser.add_argument("--tail", type=float, default=0.0, help="有人声模式的尾卡延长秒数")
    parser.add_argument("--bgm-db", type=float, default=-12.0, help="有人声模式 BGM 基础增益 dB")
    parser.add_argument("--sfx", type=Path, default=None, help="可选音效打点 JSON，支持 pop/whoosh/slam/chime/paper/pen/tick")
    args = parser.parse_args()

    cues = json.loads(args.sfx.read_text(encoding="utf-8")) if args.sfx and args.sfx.exists() else None
    if args.bgm_only:
        render_bgm_only(args.duration, args.out, args.bgm, cues)
    else:
        if not args.voice:
            parser.error("请提供 --voice <人声文件>，或使用 --bgm-only --duration <秒>")
        mix_audio(args.voice, args.out, args.bgm, args.tail, args.bgm_db, cues)


if __name__ == "__main__":
    main()
