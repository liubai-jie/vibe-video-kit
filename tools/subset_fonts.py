"""跨平台中文字体自动探测与 .woff2 极速子集化工具。

作用：
1. 自动识别 Windows（华文宋体/宋体 + 微软雅黑）与 Linux 云端（思源宋体/思源黑体）字体路径。
2. 扫描 HyperFrames 工程下所有 HTML/JS/JSON 文本，提取用到的全部汉字与 ASCII 字符集。
3. 使用 fontTools + brotli 生成仅几十 KB 的 serif-sub.woff2 与 sans-sub.woff2，
   彻底消除 HyperFrames "exceeds 2 MB inline limit" 编译警告，并实现 Windows/Linux 模板 100% 统一引用。

用法：
  python subset_fonts.py --project D:\\AI-Video\\vibe-dk-theater\\hf
"""
import argparse
import os
import subprocess
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

BASE_CHARS = (
    " !\"#$%&'()*+,-./0123456789:;<=>?@"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`"
    "abcdefghijklmnopqrstuvwxyz{|}~"
    "，。！？、；：""''「」『』（）【】《》—…·×÷±%‰°℃¥$"
)

WIN_SERIF_CANDIDATES = [
    r"C:\Windows\Fonts\STSONG.TTF",
    r"C:\Windows\Fonts\simsun.ttc",
]
WIN_SANS_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]

LINUX_SERIF_CANDIDATES = [
    str(Path.home() / "ai-video/tools/fonts/NotoSerifSC.ttc"),
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSerifCJK-Regular.ttc",
]
LINUX_SANS_CANDIDATES = [
    str(Path.home() / "ai-video/tools/fonts/NotoSansSC.ttc"),
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
]


def _fc_list_find(keywords: list[str]) -> Path | None:
    """在 Linux 下通过 fc-list 动态查找中文字体路径。"""
    try:
        out = subprocess.check_output(["fc-list", ":lang=zh", "file"], text=True, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            fpath = line.split(":")[0].strip()
            low = fpath.lower()
            if any(k in low for k in keywords) and Path(fpath).is_file():
                return Path(fpath)
    except Exception:
        pass
    return None


def find_system_font(kind: str) -> Path:
    """跨平台查找系统衬线体（serif）或无衬线黑体（sans）。"""
    if os.name == "nt":
        cands = WIN_SERIF_CANDIDATES if kind == "serif" else WIN_SANS_CANDIDATES
    else:
        cands = LINUX_SERIF_CANDIDATES if kind == "serif" else LINUX_SANS_CANDIDATES

    for p in cands:
        if Path(p).is_file():
            return Path(p)

    if os.name != "nt":
        found = _fc_list_find(["serif", "song", "ming"] if kind == "serif" else ["sans", "hei"])
        if found:
            return found

    raise FileNotFoundError(f"未找到可用的中文 {kind} 字体，请检查系统字体或运行 setup_cloud.sh")


def collect_project_chars(project_dir: Path) -> str:
    """扫描项目目录下所有源码文件，汇总唯一字符集。"""
    chars = set(BASE_CHARS)
    exts = {".html", ".htm", ".js", ".css", ".json", ".md", ".txt"}
    for p in project_dir.rglob("*"):
        if p.is_file() and p.suffix.lower() in exts and ".hyperframes" not in p.parts and "node_modules" not in p.parts:
            try:
                chars.update(p.read_text(encoding="utf-8", errors="ignore"))
            except Exception:
                pass
    return "".join(sorted(chars))


def build_woff2_subset(src_font: Path, text: str, out_woff2: Path) -> int:
    """将 TTF/TTC 字体按给定字符集裁剪并输出为紧凑 WOFF2 文件，返回字节大小。"""
    out_woff2.parent.mkdir(parents=True, exist_ok=True)
    options = subset.Options()
    options.flavor = "woff2"
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.notdef_outline = True

    font_num = 0 if src_font.suffix.lower() == ".ttc" else None
    font = TTFont(str(src_font), fontNumber=font_num, lazy=False)
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(text=text)
    subsetter.subset(font)
    font.flavor = "woff2"
    font.save(str(out_woff2))
    font.close()
    return out_woff2.stat().st_size


def subset_for_project(project_dir: Path) -> dict:
    """为指定 HyperFrames 工程生成 serif-sub.woff2 与 sans-sub.woff2。"""
    text = collect_project_chars(project_dir)
    fonts_dir = project_dir / "assets" / "fonts"

    serif_src = find_system_font("serif")
    sans_src = find_system_font("sans")

    serif_out = fonts_dir / "serif-sub.woff2"
    sans_out = fonts_dir / "sans-sub.woff2"

    serif_bytes = build_woff2_subset(serif_src, text, serif_out)
    sans_bytes = build_woff2_subset(sans_src, text, sans_out)

    info = {
        "char_count": len(text),
        "serif_src": str(serif_src),
        "serif_out": str(serif_out),
        "serif_kb": round(serif_bytes / 1024, 1),
        "sans_src": str(sans_src),
        "sans_out": str(sans_out),
        "sans_kb": round(sans_bytes / 1024, 1),
    }
    print(
        f"字体子集化完成 ({len(text)} 字符): "
        f"serif-sub.woff2={info['serif_kb']} KB ({serif_src.name}), "
        f"sans-sub.woff2={info['sans_kb']} KB ({sans_src.name})",
        flush=True,
    )
    return info


def main() -> None:
    parser = argparse.ArgumentParser(description="为 HyperFrames 项目生成跨平台轻量中文字体子集 (.woff2)")
    parser.add_argument("--project", required=True, type=Path, help="HyperFrames 项目目录（含 index.html）")
    args = parser.parse_args()
    subset_for_project(args.project.resolve())


if __name__ == "__main__":
    main()
