"""临时自测: 造一个合规交付包 + 若干坏包, 验证校验器。"""
import json
import shutil
import struct
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import check_character_delivery as C  # noqa: E402

# 临时产物放系统临时目录，不写进 docs/server-ops/tools/
ROOT = Path(tempfile.gettempdir()) / "sp_char_delivery_selftest"


def make_png(path: Path, w: int, h: int, mode="RGBA", opaque=False, transparent=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new(mode, (w, h), (0, 0, 0, 0) if mode == "RGBA" and transparent else (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([w // 4, h // 4, w * 3 // 4, h * 3 // 4], fill=(200, 60, 60, 255))
    if not transparent and mode == "RGBA":
        d.rectangle([0, 0, w - 1, h - 1], fill=(255, 255, 255, 255))
        d.rectangle([w // 4, h // 4, w * 3 // 4, h * 3 // 4], fill=(200, 60, 60, 255))
    im.save(path)


def make_mp3(path: Path, rate_idx=0, chan=3, br_idx=7, nframes=40):
    path.parent.mkdir(parents=True, exist_ok=True)
    sr = C._SR[3][rate_idx]
    kbps = C._MP3_BITRATES[(1, 3)][br_idx]
    size = 144 * kbps * 1000 // sr
    hdr = bytes([0xFF, 0xFB, (br_idx << 4) | (rate_idx << 2), (chan << 6)])
    frame = hdr + b"\x00" * (size - 4)
    path.write_bytes(frame * nframes)


def build_good(folder: Path):
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    sizes = {}
    for slot, desc, fixed, must_alpha, required, root in C.SLOTS:
        if slot == "ui/illustration_setting_sprite_sheet.png":
            w, h = 2048, 1024
        elif fixed:
            w, h = fixed
        elif slot.startswith("pixelart/"):
            w, h = 640, 480
        elif "full_shot" in slot:
            w, h = 1440, 1920
        else:
            w, h = 512, 512
        make_png(folder / slot, w, h)
        sizes[slot] = (w, h)
    for v in C.VOICE_SLOTS[:6]:
        make_mp3(folder / v)
    (folder / "delivery.json").write_text(json.dumps({
        "schema": C.SCHEMA, "character_id": "149996", "target_code": folder.name,
        "source_code": "wind_spgirl", "kind": "new",
        "template": {"character_id": "149985", "code": "wind_spgirl"},
        "rarity": 5, "element": "wind", "ranges": {"base": True, "awake": True},
        "effect_policy": "reuse", "effect_template": "wind_spgirl/battle/effect/skill_unique/wind_spgirl/wind_spgirl",
        "voice_policy": "replace", "license": "原创测试", "notes": "",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "request.md").write_text("需求单\n", encoding="utf-8")
    (folder / "effect_request.md").write_text("选择：reuse\n", encoding="utf-8")
    (folder / "voice_map.csv").write_text("file,slot,text\n", encoding="utf-8")
    return sizes


def build_bad(folder: Path):
    shutil.copytree(ROOT / "wind_spgirl_swim", folder)
    (folder / "ui" / "square_132_132_0.png").unlink()  # 删文件
    make_png(folder / "ui" / "square_132_132_0.png", 132, 131)  # 尺寸差 1px
    make_png(folder / "ui" / "square_round_95_95_0.png", 95, 95, mode="RGB", transparent=False)  # 无 alpha
    make_mp3(folder / "voice" / "ally" / "join.mp3", rate_idx=1, chan=0)  # 48k 立体声
    (folder / "__MACOSX").mkdir()
    (folder / "__MACOSX" / "._x").write_bytes(b"x")
    (folder / "ui" / "副本 1.png").write_bytes(b"x")
    dj = json.loads((folder / "delivery.json").read_text(encoding="utf-8"))
    dj["effect_policy"] = ""  # 必填缺失
    (folder / "delivery.json").write_text(json.dumps(dj, ensure_ascii=False), encoding="utf-8")
    (folder / "effect_request.md").unlink()


if __name__ == "__main__":
    ok = ROOT / "wind_spgirl_swim"
    build_good(ok)
    print("built good:", ok)
    bad = ROOT / "wind_spgirl_bad"
    if bad.exists():
        shutil.rmtree(bad)
    build_bad(bad)
    print("built bad:", bad)
