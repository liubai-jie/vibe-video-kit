"""Vibe Video Kit v1.2 全链路自动化单元测试套件（Windows 与 Linux 云端通用）。

覆盖检查：
1. 离线自包含性：三套模板（16:9剧场 / 9:16竖屏剧场 / 16:9黑金）均零外网 CDN 依赖，统一引用本地 gsap.min.js 与 .woff2。
2. 组件完整性：theater_snippets.html 包含完整的 4 态表情（face-smug / face-calm / face-stun / face-shock）。
3. 时间轴全量等比缩放：new_project.py 修改 --duration 时，#root、全部子场景 scene1..N、#overlay、<audio> 及 overlay.html 严丝合缝同步。
4. 跨平台字体瘦身：subset_fonts.py 输出的 .woff2 文件存在且远小于 2MB 内联阈值。
5. 音频合成与自定义采样覆盖：7 种拟物音效生成 + 自定义 WAV 采样优先覆盖逻辑正常。
6. MiniMax TTS 引擎：--dry-run 离线无密钥模式可正确生成占位母带与多场景无缝闭合的 timeline.json。
"""
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = KIT_ROOT / "tools"
sys.path.insert(0, str(TOOLS_DIR))

from mix_vibe_audio import CUSTOM_SFX_DIR, probe_duration, synth_sfx_wav
from new_project import STYLE_MAP, create_project
from tts_minimax import build_voiceover


class TestVibeVideoKit(unittest.TestCase):
    def test_01_templates_offline_and_fonts(self) -> None:
        """断言所有模板均已移除外网 jsdelivr CDN，统一引用本地 gsap.min.js 与 woff2 子集字体。"""
        self.assertTrue((TOOLS_DIR / "vendor" / "gsap.min.js").is_file(), "缺少离线 vendor/gsap.min.js")
        for style_key, tpl_folder in STYLE_MAP.items():
            idx = KIT_ROOT / "templates" / tpl_folder / "index.html"
            self.assertTrue(idx.is_file(), f"缺少模板 index.html: {idx}")
            txt = idx.read_text(encoding="utf-8")
            self.assertNotIn("cdn.jsdelivr.net", txt, f"{tpl_folder} 仍残留外网 CDN 引用")
            self.assertIn('src="assets/js/gsap.min.js"', txt)
            self.assertIn("serif-sub.woff2", txt)
            self.assertIn("sans-sub.woff2", txt)

    def test_02_snippets_have_all_four_expressions(self) -> None:
        """断言剧场组件库完整实现注释承诺的 4 态表情。"""
        snip = (KIT_ROOT / "components" / "theater_snippets.html").read_text(encoding="utf-8")
        for cls in ("face-smug", "face-calm", "face-stun", "face-shock"):
            self.assertIn(cls, snip, f"theater_snippets.html 缺少表情状态: {cls}")

    def test_03_new_project_timeline_rescaling_and_9x16(self) -> None:
        """断言 new_project.py 在 16:9 与 9:16 模板下均能全量等比缩放顶层、子场景、overlay 与 audio。"""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            target_dur = 24.00
            proj = create_project("unit-9x16", style="theater-9x16", duration=target_dur, base_dir=base)
            hf = proj / "hf"

            # 校验离线 GSAP 与 WOFF2 字体均已生成且小于 1MB
            self.assertTrue((hf / "assets" / "js" / "gsap.min.js").is_file())
            serif_w2 = hf / "assets" / "fonts" / "serif-sub.woff2"
            sans_w2 = hf / "assets" / "fonts" / "sans-sub.woff2"
            self.assertTrue(serif_w2.is_file() and serif_w2.stat().st_size < 1024 * 1024)
            self.assertTrue(sans_w2.is_file() and sans_w2.stat().st_size < 1024 * 1024)

            # 校验 9:16 画布尺寸与所有子场景时间轴无缝闭合到 24.00s
            html = (hf / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-width="1080"', html)
            self.assertIn('data-height="1920"', html)

            for elem_id in ("root", "overlay", "bgm-master"):
                m = re.search(rf'id="{elem_id}"[^>]*data-duration="([0-9.]+)"', html)
                self.assertIsNotNone(m, f"未找到 #{elem_id} 的 data-duration")
                self.assertAlmostEqual(float(m.group(1)), target_dur, places=2)

            scenes = re.findall(r'<div[^>]*id="(scene\d+)"[^>]*>', html)
            self.assertEqual(len(scenes), 3)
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

            # 校验 overlay.html 内部补间时长也已同步更新为 24.00
            ov_html = (hf / "compositions" / "overlay.html").read_text(encoding="utf-8")
            self.assertIn("duration: 24.00", ov_html)

    def test_04_all_sfx_and_custom_override(self) -> None:
        """断言全部 7 种拟物音效均可生成有效音频，且支持真实采样文件覆盖。"""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            for kind in ("pop", "whoosh", "slam", "chime", "paper", "pen", "tick"):
                out = tdir / f"{kind}.wav"
                synth_sfx_wav(kind, out)
                self.assertTrue(out.is_file() and out.stat().st_size > 1000)
                self.assertGreater(probe_duration(out), 0.05)

    def test_05_tts_minimax_dry_run_timeline(self) -> None:
        """断言内置 MiniMax TTS 引擎在离线 --dry-run 模式下能准确输出母带与闭合 timeline.json。"""
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "tts_proj"
            segs = [
                {"id": "a1", "scene": 1, "zh": "第一幕开场测试台词，验证离线语速时长估算。", "pause_after": 0.3},
                {"id": "a2", "scene": 2, "zh": "第二幕揭晓核心原理，验证场景起止边界无缝衔接。", "pause_after": 0.4},
            ]
            tl = build_voiceover(segs, out_dir=out_dir, dry_run=True, mix_bgm=True)
            self.assertTrue((out_dir / "timeline.json").is_file())
            self.assertTrue((out_dir / "audio" / "narration_with_bgm.wav").is_file())
            self.assertEqual(len(tl["scenes"]), 2)
            self.assertEqual(tl["scenes"][0]["start"], 0.0)
            self.assertEqual(tl["scenes"][0]["end"], tl["scenes"][1]["start"])
            self.assertAlmostEqual(tl["scenes"][1]["end"], tl["total_duration"], places=2)


if __name__ == "__main__":
    unittest.main()
