"""MiniMax 黄金克隆配音「先声后画」通用引擎 v1.2.1（Windows 与 Linux 云端通用）。

功能：
1. 读取分段台词 JSON（格式: [{"id":"s1", "scene":1, "zh":"...", "en":"...", "pause_after":0.35}, ...]）。
2. 自动加载 tools/minimax_defaults.json 音色配置与环境变量 MINIMAX_API_KEY。
3. 智能文本 + 参数 Hash 缓存校验：修改任意台词文字或音色语速参数后自动重配对应片段，无需手动删缓存；亦支持 --force 强制全量重配。
4. 零时长静音安全防护：lead_in <= 0 或 pause_after <= 0 时自动跳过静音片段生成。
5. 支持 --dry-run 离线模式与 --mix-bgm 自动闪避混音。

用法：
  python tts_minimax.py --script segments.json --out-dir ./project [--mix-bgm] [--force] [--dry-run]
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
DEFAULTS_PATH = TOOLS_DIR / "minimax_defaults.json"
sys.path.insert(0, str(TOOLS_DIR))

from mix_vibe_audio import mix_audio, probe_duration


def read_api_key() -> str:
    """从环境变量（Linux/Windows）或 Windows 用户注册表读取 MINIMAX_API_KEY。"""
    val = os.environ.get("MINIMAX_API_KEY", "").strip()
    if val:
        return val
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as key:
                reg_val, _ = winreg.QueryValueEx(key, "MINIMAX_API_KEY")
                return str(reg_val).strip()
        except OSError:
            return ""
    return ""


def compute_segment_hash(text: str, cfg: dict) -> str:
    """计算台词文本与音色配置联合指纹，确保文案或语速改动后缓存自动更新。"""
    payload = json.dumps({"text": text, "cfg": cfg}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def call_minimax_tts(api_key: str, defaults: dict, text: str, out_mp3: Path) -> None:
    """调用 MiniMax t2a_v2 接口合成单段 MP3。"""
    vs = {
        "voice_id": defaults.get("voice_id", "douyin_clone_v1"),
        "speed": float(defaults.get("speed", 1.22)),
        "vol": float(defaults.get("vol", 1.5)),
        "pitch": int(defaults.get("pitch", -1)),
    }
    if defaults.get("emotion"):
        vs["emotion"] = defaults["emotion"]

    payload = {
        "model": defaults.get("model", "speech-2.8-hd"),
        "text": text,
        "stream": False,
        "voice_setting": vs,
        "audio_setting": {
            "sample_rate": 32000,
            "bitrate": 128000,
            "format": "mp3",
            "channel": 1,
        },
    }
    req = urllib.request.Request(
        "https://api.minimaxi.com/v1/t2a_v2",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    base_resp = body.get("base_resp") or {}
    if base_resp.get("status_code", 0) != 0:
        raise RuntimeError(f"MiniMax TTS 失败: {base_resp}")
    audio_hex = (body.get("data") or {}).get("audio", "")
    if not audio_hex:
        raise RuntimeError("MiniMax 返回空音频数据")
    out_mp3.write_bytes(bytes.fromhex(audio_hex))


def build_voiceover(
    segments: list[dict],
    out_dir: Path,
    defaults: dict | None = None,
    lead_in: float = 0.35,
    fps: int = 30,
    dry_run: bool = False,
    force: bool = False,
    mix_bgm: bool = False,
    sfx_cues: list[dict] | None = None,
) -> dict:
    """执行分段配音/离线估算、拼接母带并生成精确 timeline.json。"""
    if not segments:
        raise ValueError("segments 不能为空")

    cfg = defaults or json.loads(DEFAULTS_PATH.read_text(encoding="utf-8"))
    api_key = "" if dry_run else read_api_key()
    if not dry_run and not api_key:
        raise RuntimeError("未找到环境变量 MINIMAX_API_KEY（若需离线测试可传入 --dry-run）")

    audio_dir = out_dir / "audio"
    clips_dir = audio_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    lead_in = max(0.0, float(lead_in))
    cursor = lead_in
    timeline_segments: list[dict] = []
    concat_inputs: list[Path] = []

    if lead_in > 0.0:
        lead_wav = clips_dir / "00_lead.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{lead_in:.3f}", "-c:a", "pcm_s16le", str(lead_wav)],
            check=True,
        )
        concat_inputs.append(lead_wav)

    chars_per_sec = 4.6 * float(cfg.get("speed", 1.22))

    for idx, seg in enumerate(segments):
        seg_id = seg.get("id") or f"s{idx + 1:02d}"
        scene_no = int(seg.get("scene", idx + 1))
        zh_text = str(seg["zh"]).strip()
        en_text = str(seg.get("en", "")).strip()
        pause_after = max(0.0, float(seg.get("pause_after", 0.35)))
        expect_hash = compute_segment_hash(zh_text, cfg)
        hash_file = clips_dir / f"{seg_id}.sha256"

        wav_path = clips_dir / f"{seg_id}.wav"
        if dry_run:
            est_dur = max(1.0, round(len(zh_text) / chars_per_sec, 3))
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{est_dur:.3f}", "-c:a", "pcm_s16le", str(wav_path)],
                check=True,
            )
            hash_file.write_text(expect_hash, encoding="utf-8")
        else:
            mp3_path = clips_dir / f"{seg_id}.mp3"
            cached_hash = hash_file.read_text(encoding="utf-8").strip() if hash_file.is_file() else ""
            need_regen = force or (not mp3_path.is_file()) or (cached_hash != expect_hash)
            if need_regen:
                call_minimax_tts(api_key, cfg, zh_text, mp3_path)
                hash_file.write_text(expect_hash, encoding="utf-8")
                time.sleep(0.28)
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error", "-i", str(mp3_path),
                    "-af", "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-48dB,areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-48dB,areverse,aresample=48000",
                    "-ac", "2", "-c:a", "pcm_s16le", str(wav_path),
                ],
                check=True,
            )

        dur = probe_duration(wav_path)
        start_t = cursor
        end_t = start_t + dur
        timeline_segments.append(
            {
                "id": seg_id,
                "scene": scene_no,
                "start": round(start_t, 3),
                "end": round(end_t, 3),
                "duration": round(dur, 3),
                "pause_after": pause_after,
                "hash": expect_hash,
                "zh": zh_text,
                "en": en_text,
            }
        )
        concat_inputs.append(wav_path)
        cursor = end_t

        if pause_after > 0.0:
            pause_wav = clips_dir / f"{seg_id}_pause.wav"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{pause_after:.3f}", "-c:a", "pcm_s16le", str(pause_wav)],
                check=True,
            )
            concat_inputs.append(pause_wav)
            cursor += pause_after

    concat_txt = audio_dir / "concat_list.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in concat_inputs), encoding="utf-8")

    raw_master = audio_dir / "narration_raw.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "pcm_s16le", str(raw_master)],
        check=True,
    )

    master_wav = audio_dir / "narration_master.wav"
    if dry_run:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw_master), "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(master_wav)], check=True)
    else:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(raw_master), "-af", "highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(master_wav)],
            check=True,
        )

    master_mp3 = master_wav.with_suffix(".mp3")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(master_wav), "-c:a", "libmp3lame", "-b:a", "192k", str(master_mp3)], check=True)

    final_audio = master_wav
    if mix_bgm:
        mixed_wav = audio_dir / "narration_with_bgm.wav"
        mix_audio(master_wav, mixed_wav, sfx_cues=sfx_cues)
        final_audio = mixed_wav

    total_duration = probe_duration(final_audio)

    scenes_map: dict[int, dict] = {}
    for s in timeline_segments:
        sc = s["scene"]
        if sc not in scenes_map:
            scenes_map[sc] = {"scene": sc, "start": s["start"], "end": s["end"] + s["pause_after"]}
        else:
            scenes_map[sc]["end"] = max(scenes_map[sc]["end"], s["end"] + s["pause_after"])

    scene_list = [scenes_map[k] for k in sorted(scenes_map.keys())]
    scene_list[0]["start"] = 0.0
    for i in range(len(scene_list) - 1):
        mid = round(scene_list[i]["end"], 3)
        scene_list[i]["end"] = mid
        scene_list[i + 1]["start"] = mid
    scene_list[-1]["end"] = round(total_duration, 3)

    timeline = {
        "fps": fps,
        "total_duration": round(total_duration, 3),
        "total_frames": int(round(total_duration * fps)),
        "dry_run": dry_run,
        "audio_master": str(final_audio),
        "voice_config": cfg,
        "scenes": scene_list,
        "segments": timeline_segments,
    }
    tl_path = out_dir / "timeline.json"
    tl_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"先声后画完成: {final_audio.name} | 总时长 {total_duration:.2f}s | 时间轴 -> {tl_path}", flush=True)
    return timeline


def main() -> None:
    parser = argparse.ArgumentParser(description="MiniMax 先声后画配音与时间轴生成引擎 v1.2.1")
    parser.add_argument("--script", required=True, type=Path, help="分段台词 JSON 路径")
    parser.add_argument("--out-dir", required=True, type=Path, help="输出工程根目录")
    parser.add_argument("--lead-in", type=float, default=0.35, help="片头静音缓冲秒数")
    parser.add_argument("--fps", type=int, default=30, help="目标视频帧率")
    parser.add_argument("--mix-bgm", action="store_true", help="同时混入 112.9 BPM 自动闪避 BGM")
    parser.add_argument("--sfx", type=Path, default=None, help="可选音效打点 JSON（配合 --mix-bgm）")
    parser.add_argument("--force", action="store_true", help="忽略本地哈希缓存，强制重新调用 TTS 合成全部片段")
    parser.add_argument("--dry-run", action="store_true", help="离线无密钥模式：按语速估算时长并生成占位静音与 timeline.json")
    args = parser.parse_args()

    segs = json.loads(args.script.read_text(encoding="utf-8"))
    cues = json.loads(args.sfx.read_text(encoding="utf-8")) if args.sfx and args.sfx.exists() else None
    build_voiceover(
        segments=segs,
        out_dir=args.out_dir.resolve(),
        lead_in=args.lead_in,
        fps=args.fps,
        dry_run=args.dry_run,
        force=args.force,
        mix_bgm=args.mix_bgm,
        sfx_cues=cues,
    )


if __name__ == "__main__":
    main()
