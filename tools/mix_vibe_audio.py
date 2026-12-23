"""Vibe 知识大赏本地音频分层混音器（Windows 原生，零外部付费依赖）。

功能：
1. 读取纯净人声母带（如 MiniMax 克隆配音 WAV/MP3）。
2. 自动按人声总长（+ 可选尾卡秒数）裁剪/循环默认 112.9 BPM BGM（D:\\AI-Video\\tools\\assets\\vibe-bgm.m4a）。
3. 使用 FFmpeg sidechaincompress 实现专业播音级闪避（Ducking）：人声说话时 BGM 自动压低约 10-12 dB，停顿处自然抬升。
4. 支持通过 JSON 打点清单叠加 4 种代码合成轻量音效（whoosh / pop / slam / chime，建议全片 <= 8 个）。
5. 最终输出广播级 loudnorm=I=-15:TP=-1.5:LRA=11 成品音轨（WAV + MP3）。

用法示例：
  python D:\\AI-Video\\tools\\mix_vibe_audio.py --voice narration.wav --out mixed.wav --tail 1.2
  python D:\\AI-Video\\tools\\mix_vibe_audio.py --voice narration.wav --out mixed.wav --sfx sfx_cues.json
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
    """纯 Python 合成 4 种极简高级科普音效（16-bit 48kHz 单声道）。"""
    sr = SAMPLE_RATE
    samples: list[float] = []
    if kind == "pop":
        dur = 0.14
        n = int(sr * dur)
        for i in range(n):
            t = i / sr
            freq = 320.0 + 480.0 * math.exp(-t * 28.0)
            env = math.exp(-t * 32.0) * min(1.0, t / 0.008)
            samples.append(0.45 * env * math.sin(2 * math.pi * freq * t))
    elif kind == "chime":
        dur = 0.55
        n = int(sr * dur)
        for i in range(n):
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
        n = int(sr * dur)
        for i in range(n):
            t = i / sr
            freq = 135.0 * math.exp(-t * 9.5) + 38.0
            env = math.exp(-t * 8.5) * min(1.0, t / 0.005)
            samples.append(0.68 * env * math.sin(2 * math.pi * freq * t))
    else:  # whoosh
        dur = 0.36
        n = int(sr * dur)
        state = 1234567
        for i in range(n):
            t = i / sr
            # 确定性伪随机柔化噪声 + 带通模拟扫频
            state = (1103515245 * state + 12345) & 0x7FFFFFFF
            noise = (state / 0x7FFFFFFF) * 2.0 - 1.0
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


def mix_audio(
    voice_path: Path,
    out_wav: Path,
    bgm_path: Path = DEFAULT_BGM,
    tail: float = 0.0,
    bgm_db: float = -12.0,
    sfx_cues: list[dict] | None = None,
) -> None:
    """将人声、按片长裁剪的 BGM 与可选音效混合，输出广播级响度母带。"""
    voice_dur = probe_duration(voice_path)
    total_dur = voice_dur + max(0.0, tail)
    fade_out_start = max(0.0, total_dur - 1.8)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        # 1. 预处理人声：80Hz 高通 + 补齐尾卡静音 + 统一 48kHz 立体声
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

        # 2. 按总时长循环裁剪 BGM + 淡入淡出 + 基础增益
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

        # 3. 准备音效轨（若有）
        inputs = ["-i", str(vo_clean), "-i", str(bgm_fit)]
        filter_parts = [
            "[0:a]asplit=2[vo_main][vo_sc]",
            "[1:a][vo_sc]sidechaincompress=threshold=0.025:ratio=6:attack=15:release=260[bgm_ducked]",
        ]
        mix_labels = ["[vo_main]", "[bgm_ducked]"]

        if sfx_cues:
            # 最多允许 8 个关键音效，遵循不过载原则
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
        filter_complex = ";".join(filter_parts)

        out_wav.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                *inputs,
                "-filter_complex", filter_complex,
                "-map", "[outa]",
                "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )

        # 同步输出 MP3 方便 HyperFrames 直接引用
        out_mp3 = out_wav.with_suffix(".mp3")
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(out_wav),
                "-c:a", "libmp3lame", "-b:a", "192k",
                str(out_mp3),
            ],
            check=True,
        )
    print(f"分层混音完成: {out_wav} (+ {out_mp3.name}) | 总时长 {total_dur:.2f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Vibe 知识大赏分层音频混音器")
    parser.add_argument("--voice", required=True, type=Path, help="纯净人声母带路径")
    parser.add_argument("--out", required=True, type=Path, help="输出混合 WAV 路径")
    parser.add_argument("--bgm", type=Path, default=DEFAULT_BGM, help="BGM 路径（默认 112.9 BPM vibe-bgm.m4a）")
    parser.add_argument("--tail", type=float, default=0.0, help="尾卡静音延长秒数")
    parser.add_argument("--bgm-db", type=float, default=-12.0, help="BGM 基础增益 dB")
    parser.add_argument("--sfx", type=Path, default=None, help="可选音效打点 JSON，如 [{\"at\":1.2,\"kind\":\"whoosh\"}]")
    args = parser.parse_args()

    cues = json.loads(args.sfx.read_text(encoding="utf-8")) if args.sfx and args.sfx.exists() else None
    mix_audio(args.voice, args.out, args.bgm, args.tail, args.bgm_db, cues)


if __name__ == "__main__":
    main()
