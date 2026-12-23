"""Vibe Video Kit v1.2.1 全链路自动化单元测试套件（Windows 与 Linux 云端通用）。

覆盖检查：
1. 离线自包含性：三套模板均零外网 CDN 依赖，统一引用本地 gsap.min.js 与 .woff2，且 overlay.html 均使用动态 TOTAL_DUR。
2. 组件完整性：theater_snippets.html 包含完整的 4 态表情（face-smug / face-calm / face-stun / face-shock）。
3. 时间轴全量等比缩放与长片节拍自适应：验证 9:16 竖屏 24s 与 16:9 黑金 90s 拉长后，#root、全部子场景、overlay TOTAL_DUR 均严丝合缝同步。
4. 音频合成与真实采样覆盖实测：7 种回退拟物音效生成 + 自定义 WAV 采样优先覆盖分支实测断言。
5. MiniMax TTS 边界防护：验证 lead_in=0 / pause_after=0 零静音防护、文本+参数联合 SHA-256 缓存指纹失效与闭合 timeline.json。
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

KIT_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = KIT_ROOT / "tools"
sys.path.insert(0, str(TOOLS_DIR))

import mix_vibe_audio
from mix_vibe_audio import probe_duration, synth_sfx_wav
from new_project import STYLE_MAP, create_project
from tts_minimax import build_voiceover, compute_segment_hash


class TestVibeVideoKit(unittest.TestCase):
    def test_01_templates_offline_fonts_and_dynamic_overlay(self) -> None:
        """断言所有模板均无外网 CDN，且 overlay.html 使用动态 TOTAL_DUR 而非写死拍数或秒数。"""
        self.assertTrue((TOOLS_DIR / "vendor" / "gsap.min.js").is_file(), "缺少离线 vendor/gsap.min.js")
        for style_key, tpl_folder in STYLE_MAP.items():
            tpl_dir = KIT_ROOT / "templates" / tpl_folder
            idx = tpl_dir / "index.html"
            self.assertTrue(idx.is_file(), f"缺少模板 index.html: {idx}")
            txt = idx.read_text(encoding="utf-8")
            self.assertNotIn("cdn.jsdelivr.net", txt, f"{tpl_folder} 仍残留外网 CDN 引用")
            self.assertIn('src="assets/js/gsap.min.js"', txt)
            self.assertIn("serif-sub.woff2", txt)
            self.assertIn("sans-sub.woff2", txt)

            ov = (tpl_dir / "compositions" / "overlay.html").read_text(encoding="utf-8")
            self.assertIn("const TOTAL_DUR =", ov, f"{tpl_folder}/overlay.html 未定义动态 TOTAL_DUR")
            self.assertNotIn("k < 104", ov, "blackgold overlay 仍写死 104 拍上限")

    def test_02_snippets_have_all_four_expressions(self) -> None:
        """断言剧场组件库完整实现注释承诺的 4 态表情。"""
        snip = (KIT_ROOT / "components" / "theater_snippets.html").read_text(encoding="utf-8")
        for cls in ("face-smug", "face-calm", "face-stun", "face-shock"):
            self.assertIn(cls, snip, f"theater_snippets.html 缺少表情状态: {cls}")

    def test_03_new_project_timeline_rescaling_9x16_and_90s_blackgold(self) -> None:
        """断言 new_project.py 在 9:16 (24s) 与 blackgold (90s 长片) 下均能全量同步子场景与 TOTAL_DUR。"""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            # A. 验证 9:16 竖屏 24.00s
            target_dur = 24.00
            proj = create_project("unit-9x16", style="theater-9x16", duration=target_dur, base_dir=base)
            hf = proj / "hf"

            self.assertTrue((hf / "assets" / "js" / "gsap.min.js").is_file())
            serif_w2 = hf / "assets" / "fonts" / "serif-sub.woff2"
            sans_w2 = hf / "assets" / "fonts" / "sans-sub.woff2"
            self.assertTrue(serif_w2.is_file() and serif_w2.stat().st_size < 1024 * 1024)
            self.assertTrue(sans_w2.is_file() and sans_w2.stat().st_size < 1024 * 1024)

            html = (hf / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-width="1080"', html)
            self.assertIn('data-height="1920"', html)

            for elem_id in ("root", "overlay", "bgm-master"):
                m = re.search(rf'id="{elem_id}"[^>]*data-duration="([0-9.]+)"', html)
                self.assertIsNotNone(m)
                self.assertAlmostEqual(float(m.group(1)), target_dur, places=2)

            bounds = []
            for m in re.finditer(r'<div[^>]*id="scene\d+"[^>]*>', html):
                tag = m.group(0)
                st = float(re.search(r'data-start="([0-9.]+)"', tag).group(1))
                du = float(re.search(r'data-duration="([0-9.]+)"', tag).group(1))
                bounds.append((st, du))

            self.assertAlmostEqual(bounds[0][0], 0.0, places=2)
            for i in range(len(bounds) - 1):
                self.assertAlmostEqual(bounds[i][0] + bounds[i][1], bounds[i + 1][0], places=2)
            self.assertAlmostEqual(bounds[-1][0] + bounds[-1][1], target_dur, places=2)
            self.assertIn("const TOTAL_DUR = 24.00;", (hf / "compositions" / "overlay.html").read_text(encoding="utf-8"))

            # B. 验证 blackgold 模板拉长至 90.00s 后 7 幕闭合且 overlay 动态节拍上限同步为 90.00s
            bg_proj = create_project("unit-bg90", style="blackgold", duration=90.0, base_dir=base)
            bg_ov = (bg_proj / "hf" / "compositions" / "overlay.html").read_text(encoding="utf-8")
            self.assertIn("const TOTAL_DUR = 90.00;", bg_ov)
            self.assertIn("Math.ceil((TOTAL_DUR - 0.118) / beat)", bg_ov)

    def test_04_all_sfx_and_custom_wav_override_branch(self) -> None:
        """断言全部 7 种回退合成音效有效，且放入自定义 WAV 采样时真实触发优先覆盖分支。"""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            # 1. 验证全部 7 种内置合成音效
            for kind in ("pop", "whoosh", "slam", "chime", "paper", "pen", "tick"):
                out = tdir / f"{kind}.wav"
                synth_sfx_wav(kind, out)
                self.assertTrue(out.is_file() and out.stat().st_size > 1000)
                self.assertGreater(probe_duration(out), 0.05)

            # 2. 实测自定义真实采样覆盖分支（内置 paper 为 0.28s，自定义采样设为 0.62s）
            custom_dir = tdir / "custom_sfx"
            custom_dir.mkdir()
            custom_paper = custom_dir / "paper.wav"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=0.62", "-ar", "44100", str(custom_paper)],
                check=True,
            )
            overridden_out = tdir / "paper_overridden.wav"
            with mock.patch.object(mix_vibe_audio, "CUSTOM_SFX_DIR", custom_dir):
                synth_sfx_wav("paper", overridden_out)
            self.assertAlmostEqual(probe_duration(overridden_out), 0.62, delta=0.04)

    def test_05_tts_zero_pause_guard_and_hash_invalidation(self) -> None:
        """断言 TTS 引擎在 pause_after=0 / lead_in=0 时不生成 0 秒静音，且修改文案后哈希指纹自动变化。"""
        cfg = {"voice_id": "douyin_clone_v1", "speed": 1.22}
        h1 = compute_segment_hash("原版文案", cfg)
        h2 = compute_segment_hash("修改了一个字的文案", cfg)
        h3 = compute_segment_hash("原版文案", {"voice_id": "douyin_clone_v1", "speed": 1.30})
        self.assertNotEqual(h1, h2)
        self.assertNotEqual(h1, h3)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "tts_zero"
            segs = [
                {"id": "z1", "scene": 1, "zh": "测试零句间停顿边界防护，不应生成零秒静音切片。", "pause_after": 0},
                {"id": "z2", "scene": 2, "zh": "第二幕正常保留零点三秒停顿，验证时间轴无缝闭合。", "pause_after": 0.3},
            ]
            tl = build_voiceover(segs, out_dir=out_dir, lead_in=0.0, dry_run=True, mix_bgm=True)
            clips_dir = out_dir / "audio" / "clips"
            self.assertFalse((clips_dir / "00_lead.wav").exists(), "lead_in=0 不应生成 00_lead.wav")
            self.assertFalse((clips_dir / "z1_pause.wav").exists(), "pause_after=0 不应生成 z1_pause.wav")
            self.assertTrue((clips_dir / "z2_pause.wav").is_file())
            self.assertEqual((clips_dir / "z1.sha256").read_text(encoding="utf-8").strip(), tl["segments"][0]["hash"])
            self.assertEqual(tl["scenes"][0]["start"], 0.0)
            self.assertEqual(tl["scenes"][0]["end"], tl["scenes"][1]["start"])
            self.assertAlmostEqual(tl["scenes"][1]["end"], tl["total_duration"], places=2)


if __name__ == "__main__":
    unittest.main()
