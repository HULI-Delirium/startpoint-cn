#!/usr/bin/env python3
"""StarPoint CN 新角色美术/语音交付校验器.

用法:
    python check_character_delivery.py <交付目录> [--init] [--dry-run] [--strict] [--baseline <参考包目录>]

退出码: 0=PASS, 1=FAIL, 2=用法错误

只依赖标准库; 装了 Pillow 会自动做像素级检查(透明角/空图/预乘迹象).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import struct
import sys
import zlib
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from pathlib import Path

SALT = "K6R9T9Hz22OpeIGEWB0ui6c6PYFQnJGy"
SCHEMA = "sp-cn.character-delivery/1"
MAX_MP3_KBPS = {96, 128, 160, 192, 256, 320}

# 像素资源预算 (Mpx = 百万像素)
PIXEL_BUDGET_WARN = 0.6
PIXEL_BUDGET_FAIL = 2.0

FORBIDDEN_NAMES = {"__MACOSX", ".DS_Store", "Thumbs.db", "desktop.ini"}
FORBIDDEN_EXT = {".psd", ".ai", ".xcf", ".zip", ".rar", ".7z", ".txt.bak", ".bak"}

VOICE_SLOTS = [
    "voice/ally/join.mp3",
    "voice/ally/evolution.mp3",
    *[f"voice/home/home_{i}.mp3" for i in range(10)],
    "voice/battle/battle_start_0.mp3",
    "voice/battle/battle_start_1.mp3",
    "voice/battle/skill_ready.mp3",
    "voice/battle/matched_skill_ready.mp3",
    *[f"voice/battle/skill_{i}.mp3" for i in range(4)],
    "voice/battle/power_flip_0.mp3",
    "voice/battle/power_flip_1.mp3",
    "voice/battle/outhole_0.mp3",
    "voice/battle/outhole_1.mp3",
    "voice/battle/win_0.mp3",
    "voice/battle/win_1.mp3",
]

# (slot, 说明, 固定尺寸 or None, 必须透明 or None, 是否必需, root 推定)
SLOTS: tuple[tuple[str, str, tuple[int, int] | None, bool | None, bool, str], ...] = (
    ("ui/full_shot_1440_1920_0.png", "基础态全身立绘", None, True, True, "medium"),
    ("ui/full_shot_1440_1920_1.png", "进化态全身立绘", None, True, True, "medium"),
    ("ui/skill_cutin_0.png", "技能 cut-in 横图", (1024, 512), True, True, "medium"),
    ("ui/skill_cutin_1.png", "进化技能 cut-in 横图", (1024, 512), True, True, "medium"),
    ("ui/illustration_setting_sprite_sheet.png", "插画图集", None, True, True, "medium"),
    ("ui/square_0.png", "方形头像", None, None, True, "medium"),
    ("ui/square_1.png", "方形头像(进化)", None, None, True, "medium"),
    ("ui/square_132_132_0.png", "132 方形头像", (132, 132), None, True, "medium"),
    ("ui/square_132_132_1.png", "132 方形头像(进化)", (132, 132), None, True, "medium"),
    ("ui/square_round_95_95_0.png", "95 圆角头像", (95, 95), True, True, "medium"),
    ("ui/square_round_95_95_1.png", "95 圆角头像(进化)", (95, 95), True, True, "medium"),
    ("ui/square_round_136_136_0.png", "136 圆角头像", (136, 136), True, True, "medium"),
    ("ui/square_round_136_136_1.png", "136 圆角头像(进化)", (136, 136), True, True, "medium"),
    ("ui/thumb_level_up_0.png", "升级缩略图", None, None, True, "medium"),
    ("ui/thumb_level_up_1.png", "升级缩略图(进化)", None, None, True, "medium"),
    ("ui/thumb_party_main_0.png", "编队主位缩略图", None, None, True, "medium"),
    ("ui/thumb_party_main_1.png", "编队主位缩略图(进化)", None, None, True, "medium"),
    ("ui/thumb_party_unison_0.png", "编队副位缩略图", None, None, True, "medium"),
    ("ui/thumb_party_unison_1.png", "编队副位缩略图(进化)", None, None, True, "medium"),
    ("ui/battle_control_board_0.png", "战斗技能条立绘", None, True, True, "medium"),
    ("ui/battle_control_board_1.png", "战斗技能条立绘(进化)", None, True, True, "medium"),
    ("ui/battle_member_status_0.png", "战斗队员状态头像", None, True, True, "medium"),
    ("ui/battle_member_status_1.png", "战斗队员状态头像(进化)", None, True, True, "medium"),
    ("ui/cutin_skill_chain_0.png", "连锁 cut-in 头像", None, True, True, "medium"),
    ("ui/cutin_skill_chain_1.png", "连锁 cut-in 头像(进化)", None, True, True, "medium"),
    ("pixelart/sprite_sheet.png", "战斗像素 sheet", None, True, True, "medium"),
    ("pixelart/special_sprite_sheet.png", "特殊动作 sheet", None, True, True, "medium"),
    ("ui/episode_banner_0.png", "剧情横幅(可选)", None, None, False, "medium"),
    ("ui/episode_banner_1.png", "剧情横幅(可选)", None, None, False, "medium"),
)

PNG_SIG = b"\x89PNG\r\n\x1a\n"

_MSG = {"errors": [], "warnings": [], "infos": []}


def err(msg: str) -> None:
    _MSG["errors"].append(msg)


def warn(msg: str) -> None:
    _MSG["warnings"].append(msg)


def info(msg: str) -> None:
    _MSG["infos"].append(msg)


# --------------------------------------------------------------------------- PNG

@dataclass
class PngInfo:
    w: int
    h: int
    bit_depth: int
    color_type: int
    interlace: int
    chunks: set[str] = field(default_factory=set)


def read_png(path: Path) -> PngInfo:
    with path.open("rb") as f:
        head = f.read(8)
        if head != PNG_SIG:
            raise ValueError("不是 PNG（魔数不符）")
        info_ = None
        chunks: set[str] = set()
        while True:
            raw = f.read(8)
            if len(raw) < 8:
                break
            length, ctype = struct.unpack(">I4s", raw)
            name = ctype.decode("latin-1")
            chunks.add(name)
            data = f.read(length)
            f.read(4)
            if name == "IHDR":
                if length != 13:
                    raise ValueError("IHDR 长度异常")
                w, h, bd, ct, comp, filt, inter = struct.unpack(">IIBBBBB", data)
                if comp != 0 or filt != 0:
                    raise ValueError("压缩/过滤方法非 0")
                info_ = PngInfo(w, h, bd, ct, inter, chunks)
            if name == "IEND":
                break
        if info_ is None:
            raise ValueError("缺少 IHDR")
        info_.chunks = chunks
        return info_


def deep_png_check(path: Path, png: PngInfo, must_transparent: bool) -> None:
    """装了 Pillow 才做的像素级检查。"""
    try:
        from PIL import Image
    except Exception:
        return
    try:
        with Image.open(path) as im:
            im.load()
            if im.mode not in ("RGBA", "LA", "P"):
                if im.mode == "RGB":
                    warn(f"{path.name}: RGB 无 alpha 通道，无法验证透明")
                return
            rgba = im.convert("RGBA")
            alpha = rgba.getchannel("A")
            lo, hi = alpha.getextrema()
            if hi == 0:
                err(f"{path.name}: 整张图全透明（alpha 全 0）")
                return
            if must_transparent and lo != 0:
                warn(f"{path.name}: 没有任何透明像素，确认是否忘抠图")
            if must_transparent:
                w, h = rgba.size
                corners = [rgba.getpixel((0, 0))[3], rgba.getpixel((w - 1, 0))[3],
                           rgba.getpixel((0, h - 1))[3], rgba.getpixel((w - 1, h - 1))[3]]
                if any(c != 0 for c in corners):
                    err(f"{path.name}: 四角 alpha={corners}，应为 0")
            # 空图检测: 中心 32x32 全透明 → 大概是画布放错
            w, h = rgba.size
            cx, cy = w // 2, h // 2
            box = rgba.crop((max(0, cx - 16), max(0, cy - 16), min(w, cx + 16), min(h, cy + 16)))
            if box.getchannel("A").getextrema()[1] == 0:
                warn(f"{path.name}: 画面中心全透明，主体可能放偏")
    except Exception as e:  # noqa: BLE001
        warn(f"{path.name}: Pillow 打开失败 {e}")


# --------------------------------------------------------------------------- MP3

_MP3_BITRATES = {
    (1, 3): [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0],
    (2, 3): [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0],
}
_SR = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 1: [11025, 12000, 8000], 0: [0, 0, 0]}


def read_mp3(path: Path) -> dict:
    data = path.read_bytes()
    n = len(data)
    i = 0
    if data[:3] == b"ID3":
        if n < 10:
            raise ValueError("ID3 头截断")
        size = ((data[6] & 0x7F) << 21) | ((data[7] & 0x7F) << 14) | ((data[8] & 0x7F) << 7) | (data[9] & 0x7F)
        i = 10 + size
    start = i
    frames = 0
    rates = set()
    chans = set()
    brates = set()
    xing = False
    while i + 4 <= n:
        if data[i] == 0 and data[i + 1] == 0:
            # 尾部零填充: 剩下的必须全 0
            if any(data[i:]):
                raise ValueError(f"offset {i} 处零字节后仍有非零数据")
            break
        if data[i] != 0xFF or (data[i + 1] & 0xE0) != 0xE0:
            raise ValueError(f"offset {i} 处不是帧同步 (0x{data[i]:02x}0x{data[i+1]:02x})")
        hdr = data[i:i + 4]
        ver_bits = (hdr[1] >> 3) & 0x03
        layer_bits = (hdr[1] >> 1) & 0x03
        br_idx = (hdr[2] >> 4) & 0x0F
        sr_idx = (hdr[2] >> 2) & 0x03
        padding = (hdr[2] >> 1) & 0x01
        chan_mode = (hdr[3] >> 6) & 0x03
        if ver_bits == 1 or layer_bits != 1:  # 只接受 MPEG1/2 Layer III
            raise ValueError(f"offset {i} 不是 MPEG Layer III (ver={ver_bits}, layer={layer_bits})")
        version = 3 if ver_bits == 3 else 2 if ver_bits == 2 else 0
        table = _MP3_BITRATES.get((1 if version == 3 else 2, 3))
        if table is None or br_idx >= len(table) or table[br_idx] == 0:
            raise ValueError(f"offset {i} 非法码率索引 {br_idx}")
        kbps = table[br_idx]
        rate = _SR[version][sr_idx]
        if rate == 0:
            raise ValueError(f"offset {i} 非法采样率索引 {sr_idx}")
        if version == 1:
            size = (12 * kbps * 1000 // rate + padding)
        else:
            size = (144 * kbps * 1000 // rate + padding)
        if size < 24 or i + size > n:
            raise ValueError(f"offset {i} 帧长度异常 {size}")
        payload = data[i:i + size]
        if frames == 0:
            side = 17 if chan_mode == 3 else 32
            probe = payload[4 + side: 4 + side + 64]
            if b"Xing" in probe or b"Info" in probe or b"VBRI" in payload[:64]:
                xing = True
        rates.add(rate)
        chans.add(chan_mode)
        brates.add(kbps)
        frames += 1
        i += size
    if frames == 0:
        raise ValueError("没有解析到任何 MP3 帧")
    if i < n and data[i:i + 1] != b"\x00":
        raise ValueError("帧序列结束后有多余数据")
    return {
        "frames": frames,
        "sample_rate": rates,
        "channels": chans,
        "bitrates": brates,
        "xing": xing,
        "id3_end": start,
        "bytes": n,
    }


def check_mp3(path: Path, label: str) -> None:
    try:
        m = read_mp3(path)
    except ValueError as e:
        err(f"{label}: MP3 解析失败 - {e}")
        return
    if m["sample_rate"] != {44100}:
        err(f"{label}: 采样率 {sorted(m['sample_rate'])}，必须 44100")
    if m["channels"] != {3}:
        err(f"{label}: 声道模式 {sorted(m['channels'])}，必须单声道(3)")
    if len(m["bitrates"]) != 1:
        err(f"{label}: 码率不固定 VBR {sorted(m['bitrates'])}，必须 CBR")
    elif not (m["bitrates"] & MAX_MP3_KBPS):
        warn(f"{label}: 码率 {sorted(m['bitrates'])} kbps，推荐 96")
    if m["xing"]:
        err(f"{label}: 含 Xing/Info 头，必须去掉（客户端不识别）")


# --------------------------------------------------------------------------- helpers

def sha1_path(logical: str) -> str:
    return hashlib.sha1((logical + SALT).encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def member_path(root: str, logical: str) -> str:
    h = sha1_path(logical)
    return f"production/{root}_upload/{h[:2]}/{h[2:]}"


NAME_RE = re.compile(r"^[a-z0-9_./-]+$")


def norm_rel(p: Path, base: Path) -> str:
    return p.relative_to(base).as_posix()


# --------------------------------------------------------------------------- init

def init_scaffold(folder: Path) -> int:
    code = folder.name
    if not NAME_RE.match(code) or " " in code:
        print(f"[X] 目录名必须是 target_code（小写字母/数字/下划线），当前: {code!r}")
        return 2
    for d in ("ui", "pixelart", "voice/ally", "voice/battle", "voice/home"):
        (folder / d).mkdir(parents=True, exist_ok=True)
    dj = folder / "delivery.json"
    if not dj.exists():
        dj.write_text(json.dumps({
            "schema": SCHEMA,
            "character_id": "",
            "target_code": code,
            "source_code": "",
            "kind": "new",
            "template": {"character_id": "", "code": ""},
            "rarity": 5,
            "element": "wind",
            "ranges": {"base": True, "awake": True},
            "effect_policy": "",
            "effect_template": "",
            "voice_policy": "reuse",
            "license": "",
            "notes": "",
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (folder / "request.md").write_text(
        f"""# 角色素材需求单

目标角色名称：
目标角色 ID：（不知道可留空）
改动方式：new（全新角色） / refresh（已有角色换资源）
模板角色名称与 ID：
基础态是否修改：是
进化态是否修改：是

数值与技能改动（写确定值，不要写"加强一点"）：
立绘与 UI 改动：
像素小人：复用 / 只换色 / 换轮廓服装 / 新动作
技能 Cut-in：从母版派生 / 单独源图
主动技能场上特效：复用 / 重皮 / 完全原创（另见 effect_request.md）
语音：复用 / 更换
剧情：不做 / 提供

允许复用的内容：
明确不能改动的内容：
素材来源与授权说明：
其他验收要求：

参考包：target_code={folder.name}
""", encoding="utf-8")
    (folder / "effect_request.md").write_text(
        """# 主动技场上特效策略（三选一，必须填）

选择：reuse（复用） / reskin（重皮） / original（完全原创）

- reuse    → 填入被复用角色的特效逻辑路径:
             battle/effect/<目录>/<效果名>
- reskin   → 填入模板特效路径 + 目标配色/纹理样张文件名
- original → 提供四件套: <效果名>.parts / <效果名>.timeline / <目录名>.png / <目录名>.atlas
             仅有概念图或 GIF 不算

说明：
""", encoding="utf-8")
    vm = folder / "voice_map.csv"
    if not vm.exists():
        with vm.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["file", "slot", "text", "note"])
            for s in VOICE_SLOTS:
                w.writerow([s.replace("voice/", "", 1), s.rsplit("/", 1)[0].rsplit("/", 1)[-1], "", ""])
    (folder / "README.txt").write_text(
        "1) 把 24 张 ui PNG 放进 ui/，2 张 pixelart sheet 放进 pixelart/\n"
        "2) 语音放 voice/ally|battle|home，并更新 voice_map.csv\n"
        "3) 填 delivery.json / request.md / effect_request.md\n"
        "4) 运行: python check_character_delivery.py . \n",
        encoding="utf-8")
    print(f"[OK] 骨架已生成: {folder}")
    print("     下一步: 放素材 → 填 delivery.json → 再跑一次校验")
    return 0


# --------------------------------------------------------------------------- check

def check(folder: Path, baseline: Path | None, strict: bool) -> dict:
    folder = folder.resolve()
    code = folder.name
    report: dict = {
        "schema": SCHEMA,
        "generated_at": (datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")),
        "folder": str(folder),
        "target_code": code,
        "slots": [],
        "mp3": [],
        "extra_files": [],
        "errors": [],
        "warnings": [],
        "status": "PASS",
    }

    if not folder.is_dir():
        err(f"目录不存在: {folder}")
        return _finish(report)

    # 目录名
    if not NAME_RE.match(code):
        err(f"目录名含非法字符（只允许小写字母/数字/下划线）: {code!r}")

    # 文件清单
    all_files = [p for p in folder.rglob("*") if p.is_file()]
    rels = {norm_rel(p, folder) for p in all_files}
    for rel in sorted(rels):
        parts = rel.split("/")
        bad = [x for x in parts if x in FORBIDDEN_NAMES]
        if bad:
            err(f"不允许的目录/文件: {rel}")
            continue
        if any(ord(ch) > 127 for ch in rel):
            err(f"文件名含非 ASCII 字符: {rel}")
        if " " in rel:
            err(f"文件名含空格: {rel}")
        if "@2x" in rel:
            err(f"文件名含 @2x: {rel}")
        if Path(rel).suffix.lower() in FORBIDDEN_EXT:
            err(f"不应提交的源文件类型: {rel}")
        if re.search(r"(副本|copy|新建)", rel, re.I):
            err(f"疑似副本文件: {rel}")

    # delivery.json
    dj: dict = {}
    dj_path = folder / "delivery.json"
    if not dj_path.is_file():
        err("缺少 delivery.json")
    else:
        try:
            dj = json.loads(dj_path.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            err(f"delivery.json 解析失败: {e}")
            dj = {}
        if dj:
            if dj.get("schema") != SCHEMA:
                err(f"delivery.json schema 应为 {SCHEMA}")
            if dj.get("target_code") != code:
                err(f"delivery.json target_code={dj.get('target_code')!r} 与目录名 {code!r} 不一致")
            if not dj.get("character_id"):
                warn("delivery.json 未填 character_id（新角色由制作方分配，可留空但要在需求单写明）")
            if dj.get("kind") not in ("new", "refresh"):
                err("delivery.json kind 必须是 new 或 refresh")
            if dj.get("effect_policy") not in ("reuse", "reskin", "original"):
                err("delivery.json effect_policy 必须是 reuse / reskin / original")
            if dj.get("voice_policy") not in ("reuse", "replace"):
                err("delivery.json voice_policy 必须是 reuse / replace")
            if not (dj.get("license") or "").strip():
                warn("delivery.json 未填 license（素材授权说明）")
            if not (dj.get("source_code") or "").strip() and dj.get("kind") == "refresh":
                warn("refresh 模式建议填 source_code（原包里 atlas 使用的路径前缀）")

    if not (folder / "request.md").is_file():
        err("缺少 request.md（需求单）")
    if not (folder / "effect_request.md").is_file():
        err("缺少 effect_request.md（特效策略三选一）")

    # 槽位
    present_slots: dict[str, dict] = {}
    for slot, desc, fixed, must_alpha, required, root in SLOTS:
        p = folder / slot
        logical = f"character/{code}/{slot}"
        entry = {"slot": slot, "desc": desc, "required": required, "logical": logical,
                 "root": root, "member": member_path(root, logical) if NAME_RE.match(logical) else "",
                 "exists": p.is_file()}
        if not p.is_file():
            if required:
                err(f"缺少必要文件: {slot}（{desc}）")
            else:
                info(f"可选文件未提供: {slot}")
            report["slots"].append(entry)
            continue
        try:
            png = read_png(p)
        except ValueError as e:
            err(f"{slot}: {e}")
            report["slots"].append(entry)
            continue
        entry.update({"w": png.w, "h": png.h, "bit_depth": png.bit_depth,
                      "color_type": png.color_type, "interlace": png.interlace,
                      "bytes": p.stat().st_size, "sha256": sha256_file(p)})
        if png.bit_depth != 8:
            err(f"{slot}: 位深 {png.bit_depth}，必须 8")
        if png.color_type in (3, 4):
            err(f"{slot}: 色彩类型 {png.color_type}（调色板/灰度+alpha），必须 RGBA")
        elif png.color_type == 2 and must_alpha:
            err(f"{slot}: 无 alpha 通道（RGB），该槽位必须透明")
        if png.interlace:
            err(f"{slot}: 隔行扫描 PNG，禁止")
        for bad_chunk in ("iCCP", "eXIf", "tEXt", "zTXt", "iTXt"):
            if bad_chunk in png.chunks:
                warn(f"{slot}: 含 {bad_chunk} 元数据块，建议清掉")
        if fixed and (png.w, png.h) != fixed:
            err(f"{slot}: 尺寸 {png.w}x{png.h}，必须是 {fixed[0]}x{fixed[1]}")
        if baseline:
            bp = baseline / slot
            if bp.is_file():
                try:
                    b = read_png(bp)
                    if (b.w, b.h) != (png.w, png.h):
                        err(f"{slot}: 尺寸 {png.w}x{png.h} 与参考包 {b.w}x{b.h} 不一致（必须同画布）")
                except ValueError:
                    pass
        if must_alpha:
            deep_png_check(p, png, True)
        present_slots[slot] = entry
        report["slots"].append(entry)

    # _0/_1 成对
    for base in ("ui/full_shot_1440_1920", "ui/skill_cutin", "ui/square", "ui/square_132_132",
                 "ui/square_round_95_95", "ui/square_round_136_136", "ui/thumb_level_up",
                 "ui/thumb_party_main", "ui/thumb_party_unison", "ui/battle_control_board",
                 "ui/battle_member_status", "ui/cutin_skill_chain"):
        a, b = present_slots.get(base + "_0.png"), present_slots.get(base + "_1.png")
        if a and b and (a["w"], a["h"]) != (b["w"], b["h"]):
            err(f"{base}_0/_1 尺寸不一致: {a['w']}x{a['h']} vs {b['w']}x{b['h']}")

    # 像素预算
    px = sum(e["w"] * e["h"] for k, e in present_slots.items() if k.startswith("pixelart/"))
    split = [p for p in all_files if "pixelart" in p.parts and p.suffix.lower() == ".png"
             and p.name not in ("sprite_sheet.png", "special_sprite_sheet.png")]
    for p in split:
        try:
            pi = read_png(p)
            px += pi.w * pi.h
        except ValueError:
            continue
    mpx = px / 1_000_000
    report["pixel_mpx"] = round(mpx, 3)
    if mpx > PIXEL_BUDGET_FAIL:
        err(f"像素资源合计 {mpx:.2f} Mpx 超过硬上限 {PIXEL_BUDGET_FAIL} Mpx（图集会装箱失败 U_1d93f4）")
    elif mpx > PIXEL_BUDGET_WARN:
        warn(f"像素资源合计 {mpx:.2f} Mpx 超过建议值 {PIXEL_BUDGET_WARN} Mpx")

    # 语音
    voice_policy = dj.get("voice_policy") if dj else None
    voice_files = [p for p in all_files if "voice" in p.parts and p.suffix.lower() == ".mp3"]
    for p in sorted(voice_files):
        rel = norm_rel(p, folder)
        base = p.name.lower()
        if not re.match(r"^(join|evolution|home_\d{1,2}|battle_start_[01]|skill_ready|matched_skill_ready|"
                        r"skill_[0-3]|power_flip_[01]|outhole_[01]|win_[01])\.mp3$", base):
            warn(f"语音文件名不在标准槽位: {rel}")
        check_mp3(p, rel)
        logical = f"character/{code}/{rel}"
        report["mp3"].append({"slot": rel, "logical": logical, "root": "common",
                              "member": member_path("common", logical),
                              "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    if voice_policy == "replace" and not voice_files:
        err("voice_policy=replace 但没有任何 mp3")
    if voice_policy == "replace" and voice_files and not (folder / "voice_map.csv").is_file():
        warn("交了语音但没有 voice_map.csv（台词对照表）")

    # 特效目录
    eff = [p for p in all_files if "battle" in p.parts and p.suffix == ".deflate"]
    if eff:
        parts = [p.name for p in eff if p.name.endswith(".parts.amf3.deflate")]
        tl = [p.name for p in eff if p.name.endswith(".timeline.amf3.deflate")]
        atl = [p.name for p in eff if p.name.endswith(".atlas.amf3.deflate")]
        png = [p.name for p in eff if p.suffixes[-2:] == [".png", ".deflate"]] or \
              [p.name for p in all_files if "battle" in p.parts and p.suffix == ".png"]
        if not (parts and tl and atl and png):
            err(f"battle/effect 四件套不全: parts={len(parts)} timeline={len(tl)} atlas={len(atl)} png={len(png)}")
        if (dj.get("effect_policy") if dj else None) in ("original", None) and not parts:
            err("effect_policy=original 但没交 battle/effect 四件套")

    # 多余文件
    allowed_prefix = ("ui/", "pixelart/", "voice/", "battle/")
    allowed_top = {"delivery.json", "request.md", "effect_request.md", "voice_map.csv", "README.txt"}
    for rel in sorted(rels):
        if rel in allowed_top:
            continue
        if rel.startswith(allowed_prefix):
            continue
        if rel.startswith(("voice/", "battle/")):
            continue
        report["extra_files"].append(rel)
        warn(f"包内有未约定路径的文件: {rel}")

    if strict:
        for wmsg in _MSG["warnings"]:
            _MSG["errors"].append("[strict] " + wmsg)

    report["errors"] = _MSG["errors"]
    report["warnings"] = _MSG["warnings"]
    report["infos"] = _MSG["infos"]
    return _finish(report)


def _finish(report: dict) -> dict:
    report["errors"] = _MSG["errors"]
    report["warnings"] = _MSG["warnings"]
    report["status"] = "FAIL" if _MSG["errors"] else "PASS"
    report["counts"] = {"errors": len(_MSG["errors"]), "warnings": len(_MSG["warnings"]),
                        "slots_present": sum(1 for s in report.get("slots", []) if s.get("exists"))}
    return report


def write_outputs(report: dict, folder: Path) -> None:
    out = folder.parent
    (out / "delivery-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8")
    rows = []
    for s in report.get("slots", []):
        if s.get("exists"):
            rows.append(["asset", s["slot"], s["logical"], s["root"], s["member"],
                         s.get("w", ""), s.get("h", ""), s.get("bytes", ""), s.get("sha256", "")])
    for m in report.get("mp3", []):
        rows.append(["voice", m["slot"], m["logical"], m["root"], m["member"],
                     "", "", m.get("bytes", ""), m.get("sha256", "")])
    with (out / "assets.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["kind", "slot", "logical", "root", "member_path", "w", "h", "bytes", "sha256"])
        w.writerows(rows)
    with (out / "ui_sizes.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["slot", "width", "height", "bit_depth", "color_type", "bytes"])
        for s in report.get("slots", []):
            if s.get("exists"):
                w.writerow([s["slot"], s.get("w"), s.get("h"), s.get("bit_depth"),
                            s.get("color_type"), s.get("bytes")])

    lines = [f"# 交付校验结果: {report['status']}", "",
             f"- 目录: `{report['folder']}`",
             f"- target_code: `{report.get('target_code')}`",
             f"- 时间: {report['generated_at']}",
             f"- 错误 {report.get('counts', {}).get('errors', 0)} / 警告 {report.get('counts', {}).get('warnings', 0)}",
             f"- 像素资源: {report.get('pixel_mpx', 0)} Mpx", ""]
    if report["errors"]:
        lines += ["## 必须修（FAIL）", ""] + [f"- {e}" for e in report["errors"]] + [""]
    if report["warnings"]:
        lines += ["## 建议修（WARN）", ""] + [f"- {w}" for w in report["warnings"]] + [""]
    ok = [s for s in report.get("slots", []) if s.get("exists")]
    if ok:
        lines += ["## 已收文件", "", "| 槽位 | 尺寸 | 字节 |", "|---|---|---|"]
        lines += [f"| {s['slot']} | {s.get('w')}x{s.get('h')} | {s.get('bytes')} |" for s in ok]
        lines.append("")
    (out / "delivery-summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"[OK] 报告: {out / 'delivery-report.json'}")
    print(f"[OK] 对账: {out / 'delivery-summary.md'}")
    print(f"[OK] 清单: {out / 'assets.csv'}")


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="StarPoint CN 角色素材交付校验")
    ap.add_argument("folder", help="交付目录（目录名 = target_code）")
    ap.add_argument("--init", action="store_true", help="生成骨架")
    ap.add_argument("--dry-run", action="store_true", help="只打印，不写报告")
    ap.add_argument("--strict", action="store_true", help="警告视为错误")
    ap.add_argument("--baseline", type=Path, help="参考包目录（用于同画布尺寸比对）")
    a = ap.parse_args(argv)

    folder = Path(a.folder)
    if a.init:
        return init_scaffold(folder)

    report = check(folder, a.baseline, a.strict)
    for e in report["errors"]:
        print(f"  [X] {e}")
    for w in report["warnings"]:
        print(f"  [!] {w}")
    if not a.dry_run:
        write_outputs(report, folder.resolve())
    print(f"\n== {report['status']} == 错误 {report['counts']['errors']} / 警告 {report['counts']['warnings']} "
          f"/ 已收 {report['counts']['slots_present']} 槽位 / 像素 {report.get('pixel_mpx', 0)} Mpx")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
