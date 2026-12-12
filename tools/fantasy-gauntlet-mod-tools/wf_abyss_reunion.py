#!/usr/bin/env python3
"""深渊连战：重逢 —— 30 关设计表骨架 / 锁队长配置生成。

本工具只做三件事，不碰线上资源：

  1. --template  生成空的 30 关设计表（xlsx），层号、关卡 ID、建议血量已预填；
  2. --check     校验填好的表（队长唯一性、属性不与封锁冲突、封锁 2~5 个、血量/ Boss 完整）；
  3. --emit      把表转换成开战校验用的队长锁配置 JSON + 逐关副标题文本。

事件与关卡编号（可用 --event-id 覆盖）：
    event_id       700102（700099 普通深渊、700100 深渊 EX 已占用；700101 是商店 ID，避开）
    folder         1（有限塔，与 700099 一致）
    quest_id       event_id * 1000 + 层号，即 700102001..700102030

设计约束由 validate() 强制，详见 docs/systems/abyss-reunion-design.md：
  * 每关 2~5 个封锁属性（r>=99 记为封锁，伤害≈失效，不是禁止入场）；
  * 锁定队长的属性不得落在本关封锁里（否则等于用废人打怪）；
  * 30 关队长不得重复（--allow-repeat 可关闭）；
  * 第 1 关为热身关，可不配 Boss 血量；第 2~30 关必须有 Boss 名称与正血量。
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys

try:  # Windows 终端默认 GBK，统一按 UTF-8 输出中文
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except (AttributeError, OSError):  # pragma: no cover
    pass

EVENT_ID = 700102
ROUNDS = 30
FOLDER_ID = 1
ELEMENTS = ("火", "水", "雷", "风", "光", "暗")
HP_START, HP_END = 20.0, 100.0

HEADERS = (
    "层",
    "关卡ID",
    "章节/关卡背景",
    "锁定队长·角色名",
    "锁定队长·角色ID",
    "队长属性",
    "Boss名称",
    "Boss ID(可选)",
    "Boss总血量(亿)",
    "本关封锁属性(2~5)",
    "特殊机制/领域",
    "备注",
    "抗性down",
)
SHEET_DESIGN = "关卡设计"
SHEET_HELP = "填写说明"
SHEET_ELEMENTS = "属性"


# ---------------------------------------------------------------- 基础规则

def quest_id(event_id: int, round_no: int) -> int:
    return event_id * 1000 + round_no


def baseline_hp(round_no: int) -> float:
    """对标一期普通深渊的线性血量（20 亿 -> 100 亿，诅咒前基础值）。"""
    if round_no <= 1:
        return 0.0
    if round_no >= ROUNDS:
        return HP_END
    return round(HP_START + (round_no - 2) * (HP_END - HP_START) / (ROUNDS - 2), 1)


_BAN_EMPTY_TOKENS = {"", "\\", "/", "无", "-", "—", "none", "None"}


def split_bans(text: str) -> list[str]:
    """封锁属性列：接受中英文逗号、顿号、分号；`\\` / `无` 视为「本关不封锁」。"""
    raw = str(text or "")
    for separator in ("，", "、", ";", "；", "|"):
        raw = raw.replace(separator, ",")
    return [token.strip() for token in raw.split(",") if token.strip() not in _BAN_EMPTY_TOKENS]


def subtitle_for(name: str) -> str:
    return f"本关队长：{name}（主位 1）"


# ------------------------------------------------- 伤害类型易伤（抗性down）

# 客户端 battle_enemy_condition_N 的 kind 枚举（见 RushEventQuestValues.as）：
#   0 能力伤害耐性 / 1 直击耐性 / 2 PF 耐性 / 3 技伤耐性 / 4 减益耐性
RESIST_KINDS = {"direct": 1, "power_flip": 2, "skill": 3}
RESIST_LABELS = {1: "直击", 2: "PF", 3: "技伤"}

_RESIST_ALIASES = {
    "skill": ("技伤", "技能", "技能伤害", "奥义", "skill"),
    "power_flip": ("pf", "powerflip", "power flip", "强化弹射", "弹射"),
    "direct": ("直击", "直接攻击", "普攻", "direct"),
}

DEFAULT_RESIST_RATIO = 0.3


def _resist_token(text: str) -> str | None:
    """抗性down 列 -> 'skill' / 'power_flip' / 'direct'；空值返回 None。"""
    raw = str(text or "").strip()
    if not raw or raw in _BAN_EMPTY_TOKENS:
        return None
    lowered = raw.lower()
    for token, aliases in _RESIST_ALIASES.items():
        if lowered in (alias.lower() for alias in aliases):
            return token
    return "unknown"


def _ratio_from_note(note) -> float | None:
    """（保留）备注列不做幅度解析：幅度只由 --resist-down 统一给。"""
    return None


def resist_down_for(row: dict, default_ratio: float = DEFAULT_RESIST_RATIO) -> dict | None:
    """把「抗性down」解析成一条 condition：{kind, strength, label, ratio}。

    只读 `抗性down` 这一列（备注列不参与）；幅度统一取 default_ratio。
    客户端按「伤害 × (1 - strength)」结算，所以易伤写负值（-0.3 = 受到的该类型伤害 130%）。
    """
    token = _resist_token(row.get("抗性down"))
    if token is None:
        return None
    if token == "unknown":
        return {"kind": None, "strength": None, "label": "unknown", "ratio": None}
    ratio = default_ratio
    kind = RESIST_KINDS[token]
    return {
        "kind": kind,
        "strength": round(-abs(ratio), 4),
        "label": f"{RESIST_LABELS[kind]}易伤 {round(ratio * 100, 2):g}%",
        "ratio": ratio,
    }


# ---------------------------------------------------------------- 读表

def read_rows(path: pathlib.Path) -> list[dict]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return [dict(row) for row in csv.DictReader(handle)]
    if suffix in (".xlsx", ".xlsm"):
        try:
            import openpyxl  # type: ignore
        except ImportError as exc:  # pragma: no cover - 环境缺 openpyxl 时走 csv
            raise SystemExit(f"读取 {path.name} 需要 openpyxl：{exc}")
        workbook = openpyxl.load_workbook(path, data_only=True)
        sheet = workbook[SHEET_DESIGN] if SHEET_DESIGN in workbook.sheetnames else workbook.worksheets[0]
        rows: list[dict] = []
        header = [str(cell.value).strip() if cell.value is not None else "" for cell in sheet[1]]
        for raw in sheet.iter_rows(min_row=2, values_only=True):
            if all(value in (None, "") for value in raw):
                continue
            rows.append({header[i]: raw[i] for i in range(min(len(header), len(raw)))})
        return rows
    raise SystemExit(f"不支持的表格格式：{path.name}（用 .xlsx 或 .csv）")


def _as_int(value) -> int | None:
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else None


def _as_float(value) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- 校验

def validate(rows: list[dict], event_id: int = EVENT_ID, allow_repeat: bool = False,
             default_ratio: float = DEFAULT_RESIST_RATIO) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    by_round: dict[int, dict] = {}
    for index, row in enumerate(rows, start=2):
        round_no = _as_int(row.get("层"))
        if round_no is None:
            errors.append(f"第 {index} 行：层号为空或不是整数")
            continue
        if not 1 <= round_no <= ROUNDS:
            errors.append(f"第 {index} 行：层号 {round_no} 超出 1..{ROUNDS}")
            continue
        if round_no in by_round:
            errors.append(f"第 {index} 行：层号 {round_no} 重复")
        by_round[round_no] = row

    missing = [round_no for round_no in range(1, ROUNDS + 1) if round_no not in by_round]
    if missing:
        errors.append("缺少层号：" + ", ".join(str(round_no) for round_no in missing))

    seen_ids: dict[int, int] = {}
    for round_no in sorted(by_round):
        row = by_round[round_no]
        position = f"第 {round_no} 层"
        name = str(row.get("锁定队长·角色名") or "").strip()
        character_id = _as_int(row.get("锁定队长·角色ID"))
        element = str(row.get("队长属性") or "").strip()
        bans = split_bans(row.get("本关封锁属性(2~5)"))
        boss = str(row.get("Boss名称") or "").strip()
        hp = _as_float(row.get("Boss总血量(亿)"))
        quest = _as_int(row.get("关卡ID"))

        if quest is not None and quest != quest_id(event_id, round_no):
            errors.append(f"{position}：关卡ID {quest} 与编号规则 {quest_id(event_id, round_no)} 不一致")

        if not name:
            errors.append(f"{position}：缺少锁定队长角色名")
        if character_id is None or character_id <= 0:
            errors.append(f"{position}：缺少/非法锁定队长角色ID")
        elif character_id in seen_ids:
            message = f"{position}：锁定队长角色ID {character_id} 与第 {seen_ids[character_id]} 层重复"
            (warnings if allow_repeat else errors).append(message)
        else:
            seen_ids[character_id] = round_no

        if element not in ELEMENTS:
            errors.append(f"{position}：队长属性「{element}」不在 {'/'.join(ELEMENTS)} 中")
        elif element in bans:
            errors.append(f"{position}：队长属性「{element}」落在本关封锁 {bans} 里，等于用无效输出打本关")

        if len(bans) > 5:
            errors.append(f"{position}：封锁属性最多 5 个，当前 {len(bans)} 个")
        elif len(bans) == 1:
            errors.append(f"{position}：封锁属性至少 2 个（写 0 个表示本关不封锁），当前 {len(bans)} 个")
        elif not bans:
            warnings.append(f"{position}：本关没有封锁属性（全属性开放），确认是否故意")
        unknown = [ban for ban in bans if ban not in ELEMENTS]
        if unknown:
            errors.append(f"{position}：封锁属性含未知属性 {unknown}")
        if len(set(bans)) != len(bans):
            errors.append(f"{position}：封锁属性有重复 {bans}")

        resist = resist_down_for(row, default_ratio)
        if resist is not None:
            if resist["kind"] is None:
                errors.append(
                    f"{position}：抗性down「{row.get('抗性down')}」无法识别（只认 技伤 / PF / 直击，留空表示不加）"
                )
            elif not 0 < resist["ratio"] <= 5:
                errors.append(f"{position}：抗性down 幅度 {resist['ratio']} 超出范围（0~5，即 0%~500%）")
            elif resist["ratio"] > 1:
                warnings.append(
                    f"{position}：抗性down 超过 100%（当前 {resist['ratio'] * 100:g}%），受到该类型伤害会高于原值"
                )

        if round_no == 1:
            if hp and hp > 0:
                warnings.append(f"{position}：标注为热身关，通常不需要 Boss 血量（当前 {hp}）")
        else:
            if not boss:
                errors.append(f"{position}：缺少 Boss 名称")
            if hp is None or hp <= 0:
                errors.append(f"{position}：缺少 Boss 总血量（亿）")
            else:
                expected = baseline_hp(round_no)
                if expected and abs(hp - expected) / expected > 0.25:
                    warnings.append(
                        f"{position}：血量 {hp} 亿与一期基准 {expected} 亿相差超过 25%，确认是否故意"
                    )

    return errors, warnings


# ---------------------------------------------------------------- 生成配置

def emit_config(rows: list[dict], event_id: int = EVENT_ID,
                default_ratio: float = DEFAULT_RESIST_RATIO) -> dict:
    by_round = {}
    for row in rows:
        round_no = _as_int(row.get("层"))
        if round_no is None:
            continue
        by_round[round_no] = row

    leaders = {}
    subtitles = {}
    resist_down = {}
    for round_no in range(1, ROUNDS + 1):
        row = by_round.get(round_no)
        if row is None:
            continue
        name = str(row.get("锁定队长·角色名") or "").strip()
        quest = quest_id(event_id, round_no)
        leaders[str(round_no)] = {
            "quest_id": quest,
            "character_id": _as_int(row.get("锁定队长·角色ID")),
            "name": name,
            "element": str(row.get("队长属性") or "").strip(),
            "slot": 0,
            "banned_elements": split_bans(row.get("本关封锁属性(2~5)")),
            "boss": str(row.get("Boss名称") or "").strip(),
            "hp_yi": _as_float(row.get("Boss总血量(亿)")),
        }
        subtitles[str(quest)] = subtitle_for(name)

        resist = resist_down_for(row, default_ratio)
        if resist is not None and resist["kind"] is not None:
            resist_down[str(round_no)] = {
                "quest_id": quest,
                "kind": resist["kind"],
                "strength": resist["strength"],
                "label": resist["label"],
            }

    return {
        "event_id": event_id,
        "folder_id": FOLDER_ID,
        "rounds": ROUNDS,
        "leaders": leaders,
        "subtitles": subtitles,
        "resist_down": resist_down,
    }


# ---------------------------------------------------------------- 模板

HELP_LINES = (
    ("用途", "一行一关，30 关全部填满后运行 --check，再 --emit 生成锁队长配置。"),
    ("层 / 关卡ID", "已预填，不要改；关卡 ID = 事件 ×1000 + 层号（700102001..700102030）。"),
    ("章节/关卡背景", "玩家在准备页/详情里看到的短描述，例如「雾港·旧灯塔」。"),
    ("锁定队长·角色名", "显示名，会写进副标题「本关队长：XXX（主位 1）」。"),
    ("锁定队长·角色ID", "角色主键（characters.id）；服务端按它比对队伍主位 1。"),
    ("队长属性", "火/水/雷/风/光/暗，用于校验「队长属性不得被本关封锁」。"),
    ("Boss名称 / Boss ID", "Boss 名称必填；ID 可选，留给生成脚本关联敌人模板。"),
    ("Boss总血量(亿)", "已按一期普通深渊 20→100 亿线性预填，可直接覆盖。"),
    ("本关封锁属性(2~5)", "逗号分隔，如「火,水」。封锁 = 该属性伤害≈失效，不是禁止入场。"),
    ("特殊机制/领域", "复活的诅咒、场地、增伤等设计备注，生成时写进关卡副标题/详情。"),
    ("备注", "内部备注，不进入游戏文本（本工具不读它）。"),
    ("抗性down", "本关的伤害类型易伤：填 技伤 / PF / 直击（留空 = 不加）。幅度统一由 --resist-down 决定，默认 30%。"),
)

RULES = (
    "队长属性不得出现在本关封锁列表里（校验器会拦）。",
    "每关封锁 2~5 个属性，重复或不认识的名字会被拒绝。",
    "30 关的锁定队长角色 ID 必须互不相同（想复用请加 --allow-repeat）。",
    "第 1 关是热身关，可不配 Boss；第 2~30 关必须有 Boss 名称与正血量。",
    "血量偏离一期基准 25% 以上只报警告，方便你按弱队长下调。",
)


def write_template(path: pathlib.Path, event_id: int = EVENT_ID) -> None:
    import openpyxl  # type: ignore
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = SHEET_DESIGN
    sheet.append(list(HEADERS))

    header_fill = PatternFill("solid", fgColor="1F3864")
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for round_no in range(1, ROUNDS + 1):
        sheet.append([
            round_no,
            quest_id(event_id, round_no),
            "",
            "",
            None,
            "",
            "",
            None,
            baseline_hp(round_no) if round_no > 1 else None,
            "",
            "",
            "",
            "",
        ])

    widths = {"A": 6, "B": 13, "C": 26, "D": 18, "E": 15, "F": 9, "G": 20, "H": 11, "I": 14, "J": 20, "K": 30, "L": 24, "M": 12}
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    for row in sheet.iter_rows(min_row=2, max_row=ROUNDS + 1):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    sheet.freeze_panes = "C2"

    element_validation = DataValidation(type="list", formula1='"' + ",".join(ELEMENTS) + '"', allow_blank=True)
    sheet.add_data_validation(element_validation)
    element_validation.add(f"F2:F{ROUNDS + 1}")

    help_sheet = workbook.create_sheet(SHEET_HELP)
    help_sheet.column_dimensions["A"].width = 22
    help_sheet.column_dimensions["B"].width = 90
    help_sheet.append(["字段", "说明"])
    for key, text in HELP_LINES:
        help_sheet.append([key, text])
    help_sheet.append([])
    help_sheet.append(["硬性规则", "校验器强制，不满足会直接报错"])
    for rule in RULES:
        help_sheet.append(["", rule])
    help_sheet.append([])
    help_sheet.append(["生成命令", "python -B tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion.py --check <表> && --emit <表> --out <输出目录>"])
    for cell in help_sheet["A"]:
        cell.font = Font(bold=True)
    for row in help_sheet.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    element_sheet = workbook.create_sheet(SHEET_ELEMENTS)
    element_sheet.append(["属性", "说明"])
    for element in ELEMENTS:
        element_sheet.append([element, "被封锁时该属性伤害≈失效（r>=99），仍然可以出战"])
    element_sheet.column_dimensions["A"].width = 10
    element_sheet.column_dimensions["B"].width = 60

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="深渊连战：重逢 30 关设计表 / 锁队长配置")
    parser.add_argument("--template", nargs="?", const="docs/systems/abyss-reunion-design-table.xlsx",
                        help="生成空白设计表")
    parser.add_argument("--check", metavar="TABLE", help="校验设计表")
    parser.add_argument("--emit", metavar="TABLE", help="生成锁队长配置")
    parser.add_argument("--out", default="out/abyss-reunion", help="--emit 输出目录")
    parser.add_argument("--event-id", type=int, default=EVENT_ID)
    parser.add_argument("--allow-repeat", action="store_true", help="允许 30 关复用同一队长")
    parser.add_argument("--resist-down", type=float, default=DEFAULT_RESIST_RATIO,
                        help="抗性down 列的易伤幅度，可用小数或百分数（0.3 或 30），默认 30%%")
    args = parser.parse_args(argv)

    if args.template:
        write_template(pathlib.Path(args.template), args.event_id)
        print(f"[template] 已生成 {args.template}（事件 {args.event_id}，{ROUNDS} 层）")
        return 0

    target = args.check or args.emit
    if not target:
        parser.print_help()
        return 2

    rows = read_rows(pathlib.Path(target))
    ratio = args.resist_down / 100.0 if args.resist_down > 1 else args.resist_down
    if not 0 < ratio <= 5:
        print(f"[error] --resist-down 超出范围：{args.resist_down}（允许 0~5，即 0%~500%）")
        return 1
    errors, warnings = validate(rows, args.event_id, args.allow_repeat, ratio)
    for warning in warnings:
        print(f"[warn] {warning}")
    for error in errors:
        print(f"[error] {error}")
    if errors:
        print(f"[check] 失败：{len(errors)} 个错误，{len(warnings)} 个警告")
        return 1
    print(f"[check] 通过：{ROUNDS} 层，{len(warnings)} 个警告")

    if args.emit:
        config = emit_config(rows, args.event_id, ratio)
        out_dir = pathlib.Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        leader_path = out_dir / "abyss_reunion_leaders.json"
        leader_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        subtitle_path = out_dir / "abyss_reunion_subtitles.json"
        subtitle_path.write_text(json.dumps(config["subtitles"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[emit] {leader_path}")
        print(f"[emit] {subtitle_path}")
        print(f"[emit] 抗性down：{len(config['resist_down'])}/30 层，幅度 {ratio * 100:g}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
