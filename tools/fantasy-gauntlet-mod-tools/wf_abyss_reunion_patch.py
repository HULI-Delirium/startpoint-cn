#!/usr/bin/env python3
"""深渊连战：重逢(700102) 客户端资源补丁 —— 30 层固定楼层塔。

`docs/systems/abyss-reunion-handoff.md` §9 第 3 步：把已经定稿的楼层设计
（`out/abyss-reunion/floor-plan.json` + `assets/abyss-reunion/abyss_reunion_leaders.json`）
落成一份客户端可用的 CDN 增量包：

    production/upload/<sha1 前 2 位>/<其余>   ← orderedmap 整表 + Standard Enemy ESDL

为什么是这些文件（依据见 README 与 report）：
  1. 入口/楼层清单只能来自客户端 `rush_event*` 三张表。服务端 `assets/rush_event_quest.json`
     被 content_catalog sha256 锁死，本脚本**不碰**。
  2. 血量不在 quest 行里：`boss_level[code]`（Hit: c2×c3×correction[level]×K[level]；
     Fix: c5×c6）或 Standard Enemy ESDL 的 `au[*].d.T1`。要逐层不同血量就必须逐层
     克隆 Boss 代号并重写这些行 —— 这正是 700099 `mod_rogue_*` / 700100 `mod_abyss_ex_*` 的写法。
  3. `field_data`/`zone` 是「这一层出哪只 Boss」的唯一依据（quest 行 c98 指 field），
     克隆 zone 时按**单元格精确相等**替换代号（同 `repair_abyss_ex20_exchange_115.py` 的 rows_exact）。

硬约束：
  - 不写 `assets/rush_event_quest.json` / `src/lib/assets.ts`（content_catalog sha256 死锁）；
  - 不写 `assets/asset-patch/manifest.json`（另一会话在改）→ 片段写到
    `out/abyss-reunion/manifest-fragment.json`；
  - 不覆盖 `assets/asset-patch/active/` 下任何 zip；产物只写 `out/abyss-reunion/`；
  - 不改 `wf_rogue_build.py`，只 import 复用。

用法：
    python -B wf_abyss_reunion_patch.py --check
    python -B wf_abyss_reunion_patch.py --emit
    python -B wf_abyss_reunion_patch.py --check --store D:/dsh-work/store-131/production/upload
    python -B wf_abyss_reunion_patch.py --emit --version 1.4.358 --base-version 1.4.357
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

EVENT_ID = "700102"
TEMPLATE_EVENT = "700100"          # 入口 / 楼层行 / 奖励模板
FOLDER_ID = "1"
ROUNDS = 30
EVENT_NAME = "深渊连战·重逢"
EVENT_STRING_ID = "mod_abyss_reunion_gauntlet"

CLONE_PREFIX = "mod_reunion"
FIELD_PREFIX = f"{CLONE_PREFIX}_f"
ZONE_PREFIX = f"{CLONE_PREFIX}_z"
BOSS_PREFIX = f"{CLONE_PREFIX}_b"
STANDARD_PREFIX = f"{CLONE_PREFIX}_s"
ESDL_DIR = f"battle/enemy/boss/{CLONE_PREFIX}"

SPECIAL_TABLES = {
    "conductor": "master/battle/boss/conductor.orderedmap",
    "touyakiren": "master/battle/boss/touyakiren_ceo.orderedmap",
    "orochi": "master/battle/boss/orochi.orderedmap",
}

DEFAULT_STORE = Path("D:/dsh-work/store-131/production/upload")
DEFAULT_OUT = ROOT / "out/abyss-reunion"
ZIP_FIXED_DATE = (2026, 11, 19, 0, 0, 0)
ELEMENTS = "火水雷风光暗"           # c69 与 wf_rogue_element_channel 都用这个顺序
HP_TOLERANCE = 1e-6                # fmt() 只保留 4 位小数，回读留 1e-6 相对容差


# ------------------------------------------------------------------ 小工具

def fail(message: str) -> SystemExit:
    return SystemExit(f"[abyss-reunion-patch] {message}")


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_json(path: Path, label: str):
    if not path.exists():
        raise fail(f"{label} 不存在：{path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise fail(f"{label} 不是合法 JSON（{path}）：{exc}") from exc


def write_bytes(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def write_json(path: Path, data) -> None:
    write_bytes(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def write_text(path: Path, text: str) -> None:
    write_bytes(path, text.encode("utf-8"))


# ------------------------------------------------------------------ 表读写

_HASHED: dict = {}


def hashed_rel(logical: str) -> str:
    """客户端成员相对路径：production/upload/<hashed_rel>（与 CDN 一致，含 ESDL）。"""
    if not _HASHED:
        import wf_quest_lib as q
        _HASHED["q"] = q
    return _HASHED["q"].hashed_rel(logical)


def member_name(logical: str) -> str:
    return "production/upload/" + hashed_rel(logical)


def load_tree(q, logical: str) -> dict:
    try:
        tree = q.load_table(logical)
    except FileNotFoundError as exc:
        raise fail(f"读不到 {logical}（确认 --store 指向 master 生产视图）：{exc}") from exc
    except (TypeError, ValueError) as exc:
        raise fail(f"{logical} 解析失败：{exc}") from exc
    if not isinstance(tree, dict):
        raise fail(f"{logical} 根节点不是表（{type(tree).__name__}）")
    return tree


def rebuild(q, logical: str, tree: dict) -> bytes:
    """整表重编码 + parse 自检；客户端拿到的就是这份字节。"""
    try:
        raw = q.build_node(tree)
        parsed = q.parse_node(raw)
    except (TypeError, ValueError) as exc:
        raise fail(f"{logical} 编码失败：{exc}") from exc
    if parsed != tree:
        raise fail(f"{logical} 编码后回读不等价，拒绝产出")
    return raw


def rename_cells(R, node, mapping: dict):
    """把叶子行里与 mapping 键**单元格精确相等**的值替换掉（递归所有层）。"""
    if isinstance(node, dict):
        return {key: rename_cells(R, value, mapping) for key, value in node.items()}
    if isinstance(node, (str, bytes, bytearray)):
        row = R.cells(node)
        return R.join([mapping.get(cell, cell) for cell in row],
                      isinstance(node, (bytes, bytearray)))
    raise fail(f"表节点只能是 str/dict，得到 {type(node).__name__}")


# ------------------------------------------------------------------ 输入

def load_inputs(out_dir: Path) -> dict:
    plan = read_json(out_dir / "floor-plan.json", "楼层方案")
    subtitles = read_json(out_dir / "abyss_reunion_subtitles.json", "副标题表")
    leaders = read_json(ROOT / "assets/abyss-reunion/abyss_reunion_leaders.json", "队长表")
    quests = read_json(ROOT / "assets/abyss-reunion/abyss_reunion_quests.json", "服务端任务行")

    if not isinstance(plan, list) or len(plan) != ROUNDS:
        raise fail(f"floor-plan 必须是 {ROUNDS} 项数组，得到 {len(plan) if isinstance(plan, list) else type(plan).__name__}")
    if leaders.get("event_id") != int(EVENT_ID) or leaders.get("folder_id") != int(FOLDER_ID):
        raise fail(f"队长表 event_id/folder_id 与 {EVENT_ID}/{FOLDER_ID} 不一致")
    if quests.get("event_id") != int(EVENT_ID):
        raise fail(f"任务行表 event_id 与 {EVENT_ID} 不一致")

    rounds = {}
    for item in plan:
        round_no = int(item["round"])
        if not 1 <= round_no <= ROUNDS:
            raise fail(f"楼层轮次越界：{round_no}")
        if round_no in rounds:
            raise fail(f"楼层轮次重复：{round_no}")
        rounds[round_no] = item
    if sorted(rounds) != list(range(1, ROUNDS + 1)):
        raise fail(f"楼层轮次不连续，缺 {[r for r in range(1, ROUNDS + 1) if r not in rounds]}")
    return dict(rounds=rounds, subtitles=subtitles, leaders=leaders, quests=quests)


def check_inputs(inputs: dict) -> list[str]:
    warnings = []
    leaders = inputs["leaders"]["leaders"]
    for round_no in range(1, ROUNDS + 1):
        item = inputs["rounds"][round_no]
        quest_id = str(item["quest_id"])
        leader = leaders.get(str(round_no))
        if not leader:
            raise fail(f"队长表缺第 {round_no} 层")
        if str(leader["quest_id"]) != quest_id:
            raise fail(f"第 {round_no} 层 quest_id 不一致：{leader['quest_id']} vs {quest_id}")
        if quest_id not in inputs["subtitles"]:
            raise fail(f"副标题表缺 {quest_id}")
        if quest_id not in inputs["quests"]["quests"]:
            raise fail(f"服务端任务行缺 {quest_id}")
        if not item.get("bosses") and round_no != 1:
            warnings.append(f"第 {round_no} 层没有解析到 Boss（只有第 1 层允许小怪群）")
        if not item.get("level_verified", True):
            warnings.append(
                f"第 {round_no} 层 level_verified=false"
                f"（{item.get('resolution_detail') or 'Boss 等级表无可行档'}），"
                f"照抄官方源关卡等级 {item['level']}，血量等级需人工复核")
        try:
            hp_value = float(leader["hp_yi"])
        except (TypeError, ValueError):
            raise fail(f"第 {round_no} 层 hp_yi 不是数字：{leader['hp_yi']!r}")
        if not math.isfinite(hp_value) or hp_value <= 0:
            raise fail(f"第 {round_no} 层 hp_yi 非法：{leader['hp_yi']!r}")
        for name in leader.get("banned_elements") or []:
            if name not in ELEMENTS:
                raise fail(f"第 {round_no} 层封锁属性非法：{name!r}")
    return warnings


# ------------------------------------------------------------------ 构建

def element_index(name: str) -> int:
    """队长属性（中文）→ quest 行 c69（0 基；R.patch_quest_boss_fields 断言 0<=x<6）。"""
    if name not in ELEMENTS:
        raise fail(f"属性名不在 火水雷风光暗 内：{name!r}")
    return ELEMENTS.index(name)


def hp_level(R, level: int) -> tuple[int, bool]:
    """选一个 K 已逆向确认的等级来解绝对血量；返回 (等级, 是否替换)。"""
    scale = R.GENERAL_HP_LEVEL_SCALE
    if level in scale:
        return level, False
    higher = sorted(tier for tier in scale if tier >= level)
    if not higher:
        raise fail(f"敌等级 {level} 之上没有已确认的 K 档：{sorted(scale)}")
    return higher[0], True


def per_code_native(native: dict, bosses: list[str]) -> dict[str, float]:
    """把 floor_native_hp 的分量按 Boss 代号汇总（Standard 多形态会拆成多条）。"""
    per: dict[str, float] = {}
    for component in native["components"]:
        code = str(component["code"])
        value = component.get("native_hp")
        if value is None:
            raise fail(f"Boss {code} 原始血量不可解析：{component.get('error')}")
        per[code] = per.get(code, 0.0) + float(value)
    missing = [code for code in bosses if code not in per]
    if missing:
        raise fail(f"原始血量缺 Boss 分量：{missing}")
    return per


def subtitle_text(inputs: dict, channel, details, round_no: int, item: dict,
                  hp: float | None) -> str:
    leader = inputs["leaders"]["leaders"][str(round_no)]
    pieces = ["「重逢」" + inputs["subtitles"][str(item["quest_id"])]]
    banned = [str(name) for name in leader.get("banned_elements") or []]
    if banned:
        totals = {ELEMENTS.index(name) + 1: 999.0 for name in banned}
        try:
            block = channel.encode(totals)
        except ValueError as exc:
            raise fail(f"第 {round_no} 层封锁文字生成失败：{exc}") from exc
        pieces.append("「属性封锁」" + "·".join(banned) + "属性伤害降至0.1%")
        pieces.append(block)
    label = str(item.get("boss_label") or "")
    if not label or "_" in label:
        label = details.display_enemy({"label": label or "多阶段 Boss 战斗"})
    return details.with_details(" ".join(pieces), label, hp)


def scale_boss_level(R, table: dict, donor: str, clone: str, target_hp: float,
                     level: int) -> dict:
    """把一只 Boss 的 boss_level 行改成绝对目标血量，并回读校验。"""
    if donor not in table:
        raise fail(f"boss_level 缺 {donor}")
    source = table[donor]
    row = R.cells(source)
    kind = row[0]
    if kind == "0":
        leaf, readback = R.clone_target_hit_boss_level_hp(source, target_hp, level)
        column = 2
    elif kind == "1":
        stat = R.true_stat(donor, "hp", level, table)
        if stat is None:
            raise fail(f"Fix-HP {donor} 在 lv{level} 的真实数值不可解析")
        native = stat[0] * R.GENERAL_HP_LEVEL_SCALE[level]
        leaf, column = R.clone_general_boss_level_hp(source, target_hp / native)
        readback = native * (target_hp / native)
    else:
        raise fail(f"boss_level {donor} HP kind 不支持：{kind!r}")
    table[clone] = leaf
    if abs(readback - target_hp) > max(1.0, target_hp * HP_TOLERANCE):
        raise fail(f"{clone} 血量回读偏差过大：目标 {target_hp} 回读 {readback}")
    return {"target": target_hp, "readback": readback, "column": column,
            "kind": kind, "clone": clone}


def clone_standard_boss(R, trees, resources: dict, donor: str, clone: str,
                        round_no: int, ordinal: int, target_hp: float, level: int) -> dict:
    """Standard Enemy：复制档位行 + 重写 ESDL 的 form HP（血量只存在 ESDL 里）。"""
    table = trees["standard"]
    node = table.get(donor)
    if not isinstance(node, dict):
        raise fail(f"standard_boss 缺 {donor}")
    selected = R.select_surjective_level(node, level)
    if selected is None:
        raise fail(f"standard_boss {donor} 没有 >=lv{level} 的档位")
    row = R.cells(node[str(selected)])
    if len(row) < 2 or not row[1].strip():
        raise fail(f"standard_boss {donor}@{selected} 缺资源路径")
    base_path = row[1].strip()
    logical = (base_path if base_path.endswith(".esdl.amf3.deflate")
               else base_path + ".esdl.amf3.deflate")
    tree = R._read_standard_enemy_dsl(logical, resources or None)
    native = R.standard_enemy_hp_base(tree)["base_hp"] * R.RUSH_EVENT_STANDARD_HP_SCALE
    if not native or native <= 0:
        raise fail(f"{logical} 原始 HP 不可用：{native}")
    scale = target_hp / native
    blob = R.build_standard_enemy_dsl_blob(R.scale_standard_enemy_hp_tree(tree, scale))
    new_logical = f"{ESDL_DIR}/standard_r{round_no}_{ordinal}.esdl.amf3.deflate"
    resources[new_logical] = blob
    table[clone] = {str(selected): R.join([row[0], new_logical], isinstance(node[str(selected)], bytes))}
    return {"target": target_hp, "native": native, "scale": scale, "source_esdl": logical,
            "esdl": new_logical, "selected_level": selected, "clone": clone, "kind": "standard"}


def build_patch(store: Path) -> dict:
    os.environ["WF_TARGET_STORE"] = str(store)
    import wf_quest_lib as q
    import wf_rogue_build as R
    import wf_rogue_element_channel as channel
    import wf_abyss_quest_details as details
    import wf_abyss_reunion_assets as assets_mod

    inputs = load_inputs(DEFAULT_OUT)
    warnings = check_inputs(inputs)

    tables = {
        "quest_event": R.Q_EVENT,
        "quest_folder": R.Q_FOLDER,
        "quest": R.Q_QUEST,
        "field": R.FIELD_DATA_T,
        "zone": R.ZONE_T,
        "general": R.GENERAL_BOSS,
        "variable": R.GENERAL_BOSS_VARIABLE,
        "state": R.GENERAL_BOSS_STATE,
        "standard": R.STANDARD_BOSS,
        "boss_level": R.BOSS_LEVEL,
    }
    trees = {name: load_tree(q, logical) for name, logical in tables.items()}
    # 幂等：先清掉本前缀的旧克隆（与 R 的 stale-clone purge 同思路）
    for name, tree in trees.items():
        for key in [k for k in tree if str(k).startswith(CLONE_PREFIX)]:
            del tree[key]
    original = {name: dict(tree) for name, tree in trees.items()}
    changed: set[str] = set()
    receipts: list[dict] = []
    esdl_resources: dict[str, bytes] = {}

    def special(key: str) -> dict:
        if key not in trees:
            tables[key] = SPECIAL_TABLES[key]
            trees[key] = load_tree(q, tables[key])
            original[key] = dict(trees[key])
        return trees[key]

    template_quests = trees["quest"].get(TEMPLATE_EVENT)
    template_event = trees["quest_event"].get(TEMPLATE_EVENT)
    template_folder = trees["quest_folder"].get(TEMPLATE_EVENT)
    if not isinstance(template_quests, dict) or len(template_quests) < ROUNDS + 1:
        raise fail(f"客户端任务表缺模板事件 {TEMPLATE_EVENT}")
    if not isinstance(template_event, str):
        raise fail(f"客户端事件表缺 {TEMPLATE_EVENT}")
    if not isinstance(template_folder, dict) or not isinstance(template_folder.get(FOLDER_ID), str):
        raise fail(f"{TEMPLATE_EVENT} 缺 folder {FOLDER_ID} 入口行")
    template_folder_leaf = template_folder[FOLDER_ID]

    for round_no in range(1, ROUNDS + 1):
        item = inputs["rounds"][round_no]
        leader = inputs["leaders"]["leaders"][str(round_no)]
        quest_id = str(item["quest_id"])
        level = int(item["level"])
        bosses = [str(code) for code in item.get("bosses") or []]
        if len(set(bosses)) != len(bosses):
            raise fail(f"第 {round_no} 层 Boss 代号重复：{bosses}")
        target = float(leader["hp_yi"]) * 1e8
        solve_level, substituted = hp_level(R, level) if bosses else (level, False)

        row_like = template_quests.get(str(round_no))
        if not isinstance(row_like, str):
            raise fail(f"模板事件 {TEMPLATE_EVENT} 缺第 {round_no} 层行")
        row = R.cells(row_like)
        field_old = str(item["field"])
        if field_old not in trees["field"]:
            raise fail(f"第 {round_no} 层 field 不在 field_data：{field_old}")

        receipt = {
            "r": round_no, "quest_id": quest_id,
            "pick": {
                "field": field_old, "bosses": bosses, "thumb": str(item["thumb"]),
                "label": str(item.get("boss_label") or ""), "level": level,
                "norm": list(item.get("norm") or [1.0, 1.0]),
                "thumbnail_field": str(item["thumb"]),
                "thumbnail_evidence": item.get("thumbnail_evidence"),
            },
            "clone": {"field": field_old, "zone": None, "bosses": {}},
            "hp": {"target_yi": float(leader["hp_yi"]), "target": target,
                   "natives": {}, "after": {}, "verified": not bosses,
                   "quest_level": level, "solve_level": solve_level,
                   "level_substituted": substituted},
            "level_verified": bool(item.get("level_verified", True)),
            "resolution": item.get("resolution"),
            "resolution_detail": item.get("resolution_detail"),
        }

        if bosses:
            native = R.floor_native_hp(
                bosses, solve_level, trees["standard"], trees["boss_level"],
                standard_resources=esdl_resources or None,
                standard_runtime_hp_scale=R.RUSH_EVENT_STANDARD_HP_SCALE)
            if not native.get("absolute_verified") or not native.get("native_hp"):
                raise fail(f"第 {round_no} 层原始血量不可验证：{native.get('components')}")
            per = per_code_native(native, bosses)
            receipt["hp"]["natives"] = per
            receipt["hp"]["native_total"] = native["native_hp"]

            new_field = f"{FIELD_PREFIX}{round_no}"
            new_zone = f"{ZONE_PREFIX}{round_no}"
            mapping: dict[str, str] = {}
            for ordinal, code in enumerate(bosses, start=1):
                share = target * (per[code] / native["native_hp"])
                if code in trees["general"]:
                    clone = f"{BOSS_PREFIX}{round_no}_{ordinal}"
                    mapping[code] = clone
                    trees["general"][clone] = rename_cells(R, trees["general"][code], {code: clone})
                    changed.add("general")
                    receipt["hp"]["after"][code] = scale_boss_level(
                        R, trees["boss_level"], code, clone, share, solve_level)
                    changed.add("boss_level")
                    if code in trees["variable"]:
                        trees["variable"][clone] = rename_cells(R, trees["variable"][code], {code: clone})
                        changed.add("variable")
                    # state 表按代号裸键索引（EX 的 `_state` 后缀只是历史命名），
                    # 克隆沿用 donor 的键形状，客户端对 donor 的查找路径才能命中。
                    if code in trees["state"]:
                        trees["state"][clone] = rename_cells(R, trees["state"][code], {code: clone})
                        changed.add("state")
                elif code in trees["standard"]:
                    clone = f"{STANDARD_PREFIX}{round_no}_{ordinal}"
                    mapping[code] = clone
                    receipt["hp"]["after"][code] = clone_standard_boss(
                        R, trees, esdl_resources, code, clone, round_no, ordinal, share, solve_level)
                    changed.add("standard")
                else:
                    family = next((key for key in SPECIAL_TABLES if code in special(key)), None)
                    if family is None:
                        raise fail(f"第 {round_no} 层 Boss {code} 在任何 Boss 表里都找不到")
                    clone = f"{BOSS_PREFIX}{round_no}_{ordinal}"
                    mapping[code] = clone
                    trees[family][clone] = rename_cells(R, trees[family][code], {code: clone})
                    changed.add(family)
                    receipt["hp"]["after"][code] = scale_boss_level(
                        R, trees["boss_level"], code, clone, share, solve_level)
                    changed.add("boss_level")

            field_row = R.cells(trees["field"][field_old])
            if len(field_row) != 3:
                raise fail(f"第 {round_no} 层 field 行列数={len(field_row)}，期望 3")
            zone_old = field_row[2]
            if zone_old not in trees["zone"]:
                raise fail(f"第 {round_no} 层 zone 不在 zone 表：{zone_old}")
            trees["zone"][new_zone] = rename_cells(R, trees["zone"][zone_old], mapping)
            trees["field"][new_field] = R.join(
                [field_row[0], field_row[1], new_zone], isinstance(trees["field"][field_old], bytes))
            changed.update(("zone", "field"))
            receipt["clone"].update(field=new_field, zone=new_zone, bosses=mapping)

        row[0] = quest_id
        row[1] = FOLDER_ID
        row[2] = str(round_no)
        row[3] = subtitle_text(inputs, channel, details, round_no, item, target if bosses else None)
        row[4] = f"{EVENT_NAME} 第{round_no}战"
        row[5] = str(item["thumb"])
        row[10] = EVENT_ID
        row[13] = str(inputs["rounds"][round_no - 1]["quest_id"]) if round_no > 1 else "(None)"
        row[69] = str(element_index(str(leader["element"])))
        # c95 是客户端计算敌血用的敌等级（Hit 公式里 `correction[level] × K[level]`）。
        # K 只在少数档位被逆向确认，血量又是按绝对目标反解的，所以这里必须写
        # solve_level 而不是设计表里的显示等级：否则 c95=68 会让客户端用 K[68]
        # 去乘一个按 K[79] 解出来的 c2，血量整体偏移（且偏移量未知）。
        row[95] = str(solve_level)
        # c98 必须指向本层真正要打的场地：有 Boss 时是克隆 field，小怪层则是
        # 原场地。绝不能留在模板行的 mod_abyss_ex_fN 上——那会把 700102 的某一层
        # 悄悄接到 EX 塔的场地/Boss 上。
        row[98] = str(receipt["clone"]["field"])
        server_row = inputs["quests"]["quests"][quest_id]
        for column, key in ((82, "rankPointReward"), (83, "characterExpReward"),
                            (84, "manaReward"), (85, "poolExpReward")):
            row[column] = str(server_row[key])

        tree_quest = trees["quest"].setdefault(EVENT_ID, {})
        tree_quest[str(round_no)] = R.join(row, isinstance(row_like, bytes))
        changed.add("quest")
        receipt["sub_name"] = row[3]
        receipt["row"] = list(row)
        receipts.append(receipt)

    event_row = R.cells(template_event)
    event_row[0] = EVENT_STRING_ID
    event_row[1] = EVENT_NAME
    trees["quest_event"][EVENT_ID] = R.join(event_row, isinstance(template_event, bytes))
    changed.add("quest_event")

    saved = R.EVENT_NAME
    try:
        R.EVENT_NAME = EVENT_NAME
        folder_leaf = R.build_deep_abyss_folder_leaf(template_folder_leaf, assets_mod.FOLDER_REWARDS)
    finally:
        R.EVENT_NAME = saved
    trees["quest_folder"][EVENT_ID] = {FOLDER_ID: folder_leaf}
    changed.add("quest_folder")

    members: dict[str, bytes] = {}
    inventory: list[dict] = []
    for name in sorted(changed):
        logical = tables[name]
        raw = rebuild(q, logical, trees[name])
        members[logical] = raw
        inventory.append({
            "table": name, "logical": logical, "member": member_name(logical),
            "size": len(raw), "sha256": sha256(raw),
            "before_sha256": sha256(rebuild(q, logical, original[name])) if original[name] else None,
        })
    for logical, raw in sorted(esdl_resources.items()):
        members[logical] = raw
        inventory.append({
            "table": "standard_esdl", "logical": logical, "member": member_name(logical),
            "size": len(raw), "sha256": sha256(raw), "before_sha256": None,
        })

    verify_patch(q, R, members, receipts, inputs)
    return dict(inputs=inputs, members=members, inventory=inventory,
                archive=build_zip(members), receipts=receipts,
                changed=sorted(changed), warnings=warnings,
                tables={name: tables[name] for name in changed})


# ------------------------------------------------------------------ 自检

def verify_patch(q, R, members: dict, receipts: list, inputs: dict) -> None:
    """用**序列化后的字节**回读，复核客户端将看到的内容。"""
    parsed = {logical: q.parse_node(raw) for logical, raw in members.items()
              if logical.endswith(".orderedmap")}

    def table(suffix: str) -> dict:
        for logical, tree in parsed.items():
            if logical.endswith(suffix):
                return tree
        raise fail(f"成员里缺 {suffix}")

    quests = table("rush_event_quest.orderedmap").get(EVENT_ID)
    if not isinstance(quests, dict):
        raise fail("回读后缺 700102 任务表")
    if sorted(quests, key=int) != [str(r) for r in range(1, ROUNDS + 1)]:
        raise fail(f"回读后楼层集合不对：{sorted(quests, key=int)}")

    boss_level = table("boss_level.orderedmap") if any(
        k.endswith("boss_level.orderedmap") for k in parsed) else {}
    standard = next((v for k, v in parsed.items() if k.endswith("standard_boss.orderedmap")), {})
    fields = next((v for k, v in parsed.items() if k.endswith("field_data.orderedmap")), {})
    zones = next((v for k, v in parsed.items() if k.endswith("zone.orderedmap")), {})
    esdl = {k: v for k, v in members.items() if k.endswith(".esdl.amf3.deflate")}

    for receipt in receipts:
        row = R.cells(quests[str(receipt["r"])])
        if len(row) != 103:
            raise fail(f"第 {receipt['r']} 层回读列数={len(row)}，期望 103")
        if row[0] != receipt["quest_id"] or row[2] != str(receipt["r"]):
            raise fail(f"第 {receipt['r']} 层 quest_id/轮次回读不一致")
        if row[3] != receipt["sub_name"]:
            raise fail(f"第 {receipt['r']} 层副标题回读不一致")
        if "【关卡资料：" not in row[3]:
            raise fail(f"第 {receipt['r']} 层缺【关卡资料】块")

        banned = inputs["leaders"]["leaders"][str(receipt["r"])].get("banned_elements") or []
        blocks = row[3].count("【属性伤害：")
        if blocks != (1 if banned else 0):
            raise fail(f"第 {receipt['r']} 层属性封锁块数量={blocks}，期望 {1 if banned else 0}")

        solve_level = receipt["hp"]["solve_level"]
        if row[95] != str(solve_level):
            raise fail(f"第 {receipt['r']} 层 c95={row[95]}，期望 {solve_level}"
                       "（c95 是敌血公式的等级输入，必须等于反解所用档位）")
        if receipt["clone"]["bosses"] and int(row[95]) not in R.GENERAL_HP_LEVEL_SCALE:
            raise fail(f"第 {receipt['r']} 层 c95={row[95]} 不在已确认的 K 档位："
                       f"{sorted(R.GENERAL_HP_LEVEL_SCALE)}")

        clones = list((receipt["clone"]["bosses"] or {}).values())
        if row[98] != receipt["clone"]["field"]:
            raise fail(f"第 {receipt['r']} 层 c98={row[98]}，"
                       f"期望 {receipt['clone']['field']}（场地指错会打到别的塔）")
        if row[98].startswith(("mod_abyss_ex_", "mod_rogue_")):
            raise fail(f"第 {receipt['r']} 层 c98 落在别的私有前缀上：{row[98]}")
        if not clones:
            receipt["hp"]["verified"] = True
            continue
        field_key = receipt["clone"]["field"]
        zone_key = receipt["clone"]["zone"]
        if field_key not in fields or zone_key not in zones:
            raise fail(f"第 {receipt['r']} 层回读缺 field/zone：{field_key} / {zone_key}")
        field_row = R.cells(fields[field_key])
        if len(field_row) != 3 or field_row[2] != zone_key:
            raise fail(f"第 {receipt['r']} 层 field→zone 链接不对：{field_row}")
        zone_cells = {cell for leaf in zones[zone_key].values()
                      for cell in R.cells(leaf)} if isinstance(zones[zone_key], dict) \
            else set(R.cells(zones[zone_key]))
        mapping = receipt["clone"]["bosses"]
        missing = [new for new in mapping.values() if new not in zone_cells]
        leftover = [old for old in mapping if old in zone_cells]
        if missing or leftover:
            raise fail(f"第 {receipt['r']} 层 zone 代号替换不完整：缺 {missing} / 残留 {leftover}")
        native = R.floor_native_hp(
            clones, int(receipt["hp"]["solve_level"]), standard, boss_level,
            standard_resources=esdl or None,
            standard_runtime_hp_scale=R.RUSH_EVENT_STANDARD_HP_SCALE)
        if not native.get("absolute_verified"):
            raise fail(f"第 {receipt['r']} 层克隆后血量不可验证：{native.get('components')}")
        readback = native["native_hp"]
        target = receipt["hp"]["target"]
        if abs(readback - target) > max(1.0, target * HP_TOLERANCE):
            raise fail(f"第 {receipt['r']} 层克隆后血量回读偏差：{readback} vs {target}")
        receipt["hp"]["verified"] = True
        receipt["hp"]["after_total"] = readback


# ------------------------------------------------------------------ 产物

def archive_name(base_version: str, version: str) -> str:
    return f"pinball-{base_version}-{version}-1-reunion-tower.zip"


def build_zip(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for logical, raw in sorted(members.items()):
            info = zipfile.ZipInfo(member_name(logical), ZIP_FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw)
    payload = buffer.getvalue()
    expected = {member_name(logical) for logical in members}
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if archive.testzip() is not None:
            raise fail("zip 自检失败")
        if set(archive.namelist()) != expected:
            raise fail("zip 成员清单与预期不一致")
        for logical, raw in members.items():
            if archive.read(member_name(logical)) != raw:
                raise fail(f"zip 内 {logical} 内容不一致")
    return payload


def manifest_entry(version: str, base_version: str, archive: bytes, members: dict) -> dict:
    files = sorted(member_name(logical) for logical in members)
    name = archive_name(base_version, version)
    return {
        "id": f"abyss-reunion-tower-{version}",
        "type": "patch",
        "name": f"深渊连战·重逢 {ROUNDS} 层塔（{EVENT_ID}）",
        "description": (
            f"新增第三条深渊 rush 事件 {EVENT_ID}：{ROUNDS} 层固定塔，逐层私有 "
            "field/zone/Boss 克隆与绝对血量，副标题带队长、属性封锁与关卡资料。"
            "服务端任务行由 src/lib/abyss-reunion-quests.ts 运行时提供，本包只改客户端资源。"
        ),
        "version": version,
        "depends_on": base_version,
        "enabled": True,
        "candidate_only": True,
        "archive": name,
        "archive_size": len(archive),
        "chain": [name],
        "files": files,
        "archive_integrity": [{
            "name": name, "size": len(archive), "sha256": sha256(archive),
            "members": len(members), "files": files,
        }],
        "created_at": "2026-11-19",
        "audit": {"directory": "out/abyss-reunion/patch", "report": "report.json"},
    }


def emit(result: dict, version: str, base_version: str, out_dir: Path) -> dict:
    patch_dir = out_dir / "patch"
    archive = result["archive"]
    zip_path = patch_dir / archive_name(base_version, version)
    write_bytes(zip_path, archive)
    for logical, raw in result["members"].items():
        write_bytes(patch_dir / "upload" / hashed_rel(logical), raw)

    entry = manifest_entry(version, base_version, archive, result["members"])
    write_json(out_dir / "manifest-fragment.json", {
        "note": (
            "把 entry 追加到 assets/asset-patch/manifest.json 的 patches[] 末尾，"
            "并把顶层 cdn_version 改成 entry.version；本脚本不写该文件（另一会话在改）。"
            "zip 需要人工放进 assets/asset-patch/active/ 后才会被服务端列出。"
        ),
        "insert_into": "assets/asset-patch/manifest.json",
        "insert_at": "patches[] 末尾",
        "entry": entry,
        "cdn_version_after": version,
    })
    write_json(patch_dir / "manifest-entry.json", entry)
    write_json(patch_dir / "floor-details.json", result["receipts"])
    write_json(patch_dir / "resource-inventory.json", result["inventory"])
    return {"zip_path": zip_path, "entry": entry}


def build_report(result: dict, version: str, base_version: str, zip_path: Path) -> dict:
    inputs = result["inputs"]
    floors = result["receipts"]
    leaders = inputs["leaders"]["leaders"]
    return {
        "status": "built_verified",
        "event_id": int(EVENT_ID),
        "event_name": EVENT_NAME,
        "event_string_id": EVENT_STRING_ID,
        "folder_id": int(FOLDER_ID),
        "rounds": ROUNDS,
        "version": version,
        "base_version": base_version,
        "archive": {
            "name": zip_path.name,
            "size": zip_path.stat().st_size if zip_path.exists() else len(result["archive"]),
            "sha256": sha256(result["archive"]),
            "members": len(result["members"]),
        },
        "changed_tables": result["changed"],
        "changed_logicals": sorted(result["members"]),
        "floor_count": len(floors),
        "floors_with_boss": [f["r"] for f in floors if f["hp"]["natives"]],
        "floors_without_boss": [f["r"] for f in floors if not f["hp"]["natives"]],
        "hp_targets_yi": {f["r"]: f["hp"]["target_yi"] for f in floors},
        "hp_verified": all(f["hp"]["verified"] for f in floors),
        "level_verified_false": [f["r"] for f in floors if not f["level_verified"]],
        "hp_level_substituted": [f["r"] for f in floors if f["hp"]["level_substituted"]],
        "bans_empty": [f["r"] for f in floors
                       if not (leaders[str(f["r"])].get("banned_elements") or [])],
        "clone_counts": {
            "general_or_special": sum(
                1 for f in floors for code in (f["clone"]["bosses"] or {}).values()
                if not code.startswith(STANDARD_PREFIX)),
            "standard": sum(
                1 for f in floors for code in (f["clone"]["bosses"] or {}).values()
                if code.startswith(STANDARD_PREFIX)),
            "total": sum(len(f["clone"]["bosses"] or {}) for f in floors),
        },
        "protected_files": {
            "assets/rush_event_quest.json": "未改动（content_catalog sha256 锁）",
            "assets/asset-patch/manifest.json": "未改动（片段见 out/abyss-reunion/manifest-fragment.json）",
            "tools/fantasy-gauntlet-mod-tools/wf_rogue_build.py": "未改动（只 import 复用）",
        },
        "warnings": result["warnings"],
        "assumptions": [
            f"客户端 rush 事件入口能显示第三条事件 {EVENT_ID}（APK 层未验证）",
            "属性封锁文字走 sub_name(c3) 的【属性伤害：…】通道",
            "绝对血量写入 boss_level.c2（Hit，曲线改 hit_hp_boss）或 c5（Fix）",
            "Standard Enemy 血量在 ESDL form HP，运行倍率取 RUSH_EVENT_STANDARD_HP_SCALE=1.0",
        ],
        "unverified": [
            "第 4/6/24 层 level_verified=false：Boss 等级表无可行档，等级照抄官方源关卡",
            "第 4 层 quest 等级 68 不在已逆向 K 档（79/80/89/90/99/100），血量按 79 档求解",
            "未连测试服、未实机验证、未发版",
        ],
    }


def build_readme(result: dict, version: str, base_version: str) -> str:
    floors = result["receipts"]
    lines = []
    for floor in floors:
        hp = floor["hp"]
        clones = floor["clone"]["bosses"] or {}
        if hp["natives"]:
            after = f"{hp.get('after_total', 0) / 1e8:.2f}"
        else:
            after = "—"
        lines.append(
            f"| {floor['r']} | {floor['quest_id']} | {floor['pick']['label'] or '-'} "
            f"| {', '.join(floor['pick']['bosses']) or '-'} | {floor['pick']['level']} "
            f"| {hp['target_yi']:.2f} | {after} "
            f"| {'、'.join(f'{k}→{v}' for k, v in clones.items()) or '（无 Boss）'} |")
    table = (
        "| 层 | quest | Boss | 原 Boss 代号 | lv | 目标(亿) | 回读(亿) | 克隆 |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n" + "\n".join(lines))

    inventory = "\n".join(
        f"| `{row['member']}` | `{row['logical']}` | {row['size']} | {row['sha256'][:12]}… |"
        for row in result["inventory"])
    return f"""# 深渊连战·重逢（{EVENT_ID}）客户端资源补丁

`{base_version}` → `{version}`，产物 `{archive_name(base_version, version)}`
（{len(result['members'])} 个成员）。

## 客户端侧改了什么

1. **第三条 rush 事件入口**：`rush_event` 增加 `{EVENT_ID}`
   （string id `{EVENT_STRING_ID}`，显示名「{EVENT_NAME}」），横幅/背景复用 700100 的 EX 素材。
2. **folder 1 = {ROUNDS} 层塔**：`rush_event_quest_folder` 的 `{EVENT_ID}` 只有 folder `1`，
   没有 folder 2「无尽战斗」，也没有 round 99 行（固定楼层塔）。
3. **30 层 quest 行**（客户端 103 列）：c0 quest、c1 folder、c2 轮次、c3 副标题、
   c4 标题、c5 封面、c10 事件、c13 前置层、c69 推荐属性（队长属性，0 基）、
   c95 敌等级、c98 field、c82–85 奖励（与服务端行一致）。
4. **副标题**（c3）= `「重逢」本关队长：…（主位 N）` + `「属性封锁」…` + `【属性伤害：…】`
   + `【关卡资料：{{"enemy":…,"hp":"Boss 总血量约 X 亿（包含本关血量诅咒）"}}】`；
   16/17/30 层不封锁，所以只有队长段 + 关卡资料段。
5. **逐层私有战斗数据**：`field_data`/`zone` → `{FIELD_PREFIX}N`/`{ZONE_PREFIX}N`；
   Boss → `{BOSS_PREFIX}N_M`（Standard 为 `{STANDARD_PREFIX}N_M`），并写绝对血量。

## 为什么每个文件都需要（推导依据）

| 表 / 资源 | 作用 | 依据 |
| --- | --- | --- |
| `master/quest/event/rush_event.orderedmap` | 事件本体（string id、名称、横幅、BGM、token id） | 700099/700100 同表；缺这行客户端看不到入口 |
| `master/quest/event/rush_event_quest_folder.orderedmap` | folder 1 名称/封面/奖励 | 700099/700100 folder 1 的 37 列同构行 |
| `master/quest/event/rush_event_quest.orderedmap` | 30 层 103 列 quest 行 | c98 指 field、c95 等级、c3 副标题；客户端唯一楼层来源 |
| `master/battle/field_data.orderedmap` | 每层场地 `[terrain, path, zone]` | 700099/700100 都是 `mod_*_fN` 克隆 |
| `master/battle/zone.orderedmap` | 每层 Boss 槽位 | 按单元格精确替换代号（同 `rows_exact` 先例） |
| `master/battle/boss/general_boss.orderedmap` | 私有 Boss 定义（含免疫动作与素材路径） | EX 库有 31 个 `mod_abyss_ex_bossN` |
| `master/battle/boss/boss_level.orderedmap` | 绝对血量（Hit c2×c3×corr×K / Fix c5×c6） | 血量唯一入口；EX 库 31 行 |
| `master/battle/boss/general_boss_variable.orderedmap` | 镜头/变体（有才克隆） | EX 库 30 行 |
| `master/battle/boss/general_boss_state.orderedmap` | 伤害判定状态（有才克隆） | EX 库 6 行 |
| `master/battle/boss/standard_boss.orderedmap` | Standard 档位 → ESDL 路径 | 22/23/28 层属 Standard 家族 |
| `battle/enemy/boss/{CLONE_PREFIX}/standard_rN_M.esdl.amf3.deflate` | Standard form HP | 血量在 ESDL `au[*].d.T1`，不在表里 |
| `master/battle/boss/{{conductor,touyakiren_ceo,orochi}}.orderedmap` | 专用家族定义（13/15/17 层） | 有 `mod_rogue_conductor25` / `mod_rogue_touyakiren_ceo11` 先例 |

## 与 700099 / 700100 的异同

- **继承**：三段式副标题、「关卡资料」JSON 通道、folder 37 列结构、`mod_*` 私有克隆思路、
  `boss_level` 绝对血量写法、Standard ESDL 缩放工具链、`guarantee_element_bans` 的封锁语义。
- **700102 特有**：新事件 id/string id；每层封锁「队长属性以外的五属」（16/17/30 层不封锁）；
  血量直接取设计表 `hp_yi`（30–1000 亿），不走 `boss_target_hp` 曲线；
  没有 folder 2 与 round 99。

## 楼层表

{table}

## 成员清单

| 成员 | 逻辑名 | 字节 | sha256 |
| --- | --- | --- | --- |
{inventory}

## 需要人工复核

- 第 4/6/24 层 `level_verified=false`（Boss 等级表无可行档，等级照抄官方源关卡）。
- 第 4 层设计等级 68 不在已逆向 K 档（79/80/89/90/99/100），血量按 79 档反解，因此 c95 落表 79（`level_substituted`）。c95 是敌血公式的等级输入，必须等于反解档位，否则客户端会用未知的 K 去乘按 79 档解出的基数。第 6/24 层等级 80 本身就是已确认档位。
- 客户端能否显示**第三条** rush 入口未在设备上验证（APK 层）。
- 服务端 `assets/rush_event_quest_folder.json` 目前给 {EVENT_ID} 记了 folder 1/2，
  与本包「只有 folder 1」不一致，需服务端会话确认；本脚本不改服务端。
"""


# ------------------------------------------------------------------ main

def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            pass
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="只校验，不写文件")
    parser.add_argument("--emit", action="store_true", help="写出补丁包与报告（幂等）")
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE, help="master 生产视图目录")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="产物根目录")
    parser.add_argument("--version", default="1.4.358", help="本补丁版本号")
    parser.add_argument("--base-version", default="1.4.357", help="依赖的上一版本")
    args = parser.parse_args()
    if not args.check and not args.emit:
        parser.error("需要 --check 或 --emit")
    if not args.store.exists():
        raise fail(f"--store 不存在：{args.store}")

    result = build_patch(args.store)
    print(f"[check] {EVENT_ID} {len(result['receipts'])} 层，"
          f"{len(result['changed'])} 张表 / {len(result['members'])} 个成员")
    for warning in result["warnings"]:
        print(f"[warn] {warning}")

    if args.emit:
        written = emit(result, args.version, args.base_version, args.out)
        report = build_report(result, args.version, args.base_version, written["zip_path"])
        write_json(args.out / "patch" / "report.json", report)
        write_text(args.out / "patch" / "README.md",
                   build_readme(result, args.version, args.base_version))
        print(f"[emit] {written['zip_path']} ({len(result['archive'])} bytes, "
              f"sha256 {sha256(result['archive'])})")
        print(f"[emit] {args.out / 'manifest-fragment.json'}")
        print("[emit] 人工步骤：zip 放进 assets/asset-patch/active/、entry 追加进 manifest.json")

    errors = run_checks(result)
    for line in errors:
        print(f"[error] {line}")
    if errors:
        return 1
    print(f"[check] 通过：{len(result['receipts'])} 层血量与副标题全部回读一致")
    return 0


def run_checks(result: dict) -> list[str]:
    errors = []
    for floor in result["receipts"]:
        if not floor["hp"]["verified"]:
            errors.append(f"第 {floor['r']} 层血量未验证")
        if floor["row"][0] != floor["quest_id"]:
            errors.append(f"第 {floor['r']} 层 quest_id 与行不符")
        if floor["clone"]["bosses"] and not floor["clone"]["field"].startswith(FIELD_PREFIX):
            errors.append(f"第 {floor['r']} 层 field 没克隆")
    if not result["members"]:
        errors.append("没有任何成员")
    return errors


if __name__ == "__main__":
    raise SystemExit(main())
