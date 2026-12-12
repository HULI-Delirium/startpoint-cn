#!/usr/bin/env python3
"""深渊连战：重逢 —— 把 30 层登记进服务端资源表。

分层职责（别混）：

  wf_abyss_reunion.py        设计表 -> 队长锁配置 + 逐关副标题
  wf_abyss_reunion_floors.py 30 个 Boss -> 真实 quest field（客户端关卡资源）
  本工具                      服务端自有表：重逢任务行 / folder 奖励 / rogue_event

本工具不改任何客户端资源包，只补服务端读得到的表：

  assets/abyss-reunion/abyss_reunion_quests.json  700102001..700102030 精简任务行
  assets/rush_event_quest_folder.json             700102 -> folder 1（有限塔）奖励
  assets/rogue_event.json                         events["700102"]（塔的层数、逐层掉落）

**任务行为什么不写进 assets/rush_event_quest.json**：那张表被 content_catalog.json
的 serverResources 用 sha256 锁着（src/lib/content-operations.ts 里 direct 的
readFileSync 比对）。往里加一行，700099/700100 等所有 rush_event 内容的定义身份就
全部失配，内容运营对它们会一律 409「需要先重导出并核对资源和规则」。所以重逢的
任务行放在自己目录下，由 src/lib/abyss-reunion-quests.ts 读取，--check 会专门
确认受审表没有被污染。

三张表都是「缺了就开不了战」的硬依赖：任务行缺失时 battle/start 直接
"Quest doesn't exist."，folder 行缺失时 totalRounds 落回旧的两关默认值。

用法：
  python -B tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion_assets.py --check
  python -B tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion_assets.py --emit

事件与层数口径与 wf_abyss_reunion.py 一致（700102 / folder 1 / 30 层）。
"""

from __future__ import annotations

import argparse
import copy
import json
import pathlib
import sys

try:  # Windows 终端默认 GBK，统一按 UTF-8 输出中文
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except (AttributeError, OSError):  # pragma: no cover
    pass

EVENT_ID = 700102
FOLDER_ID = 1
ROUNDS = 30

REPO = pathlib.Path(__file__).resolve().parents[2]

# 每张表各写各的缩进，写完的 diff 才只有新增的那几段。
TABLES = {
    "quests": ("assets/rush_event_quest.json", 1),
    "folders": ("assets/rush_event_quest_folder.json", 2),
    "rogue": ("assets/rogue_event.json", 2),
}
# 重逢自己的任务行：不受 content_catalog 的 sha256 约束，可以自由增删。
REUNION_QUESTS = ("assets/abyss-reunion/abyss_reunion_quests.json", 2)

LEADERS = "assets/abyss-reunion/abyss_reunion_leaders.json"

# 700100001 的奖励口径：所有深渊层共用同一组数值，客户端不读，服务端只做记账。
QUEST_TEMPLATE = {
    "name": "",
    "bRankTime": 0,
    "aRankTime": 0,
    "sRankTime": 0,
    "sPlusRankTime": 0,
    "rankPointReward": 23,
    "characterExpReward": 58,
    "manaReward": 195,
    "poolExpReward": 58,
}
QUEST_REWARD_FIELDS = tuple(QUEST_TEMPLATE)

# 700100 folder 1 的四件通关奖励：宝珠 / 深渊凭证 / 两个通用素材。
FOLDER_REWARDS = [
    {"type": 0, "id": 99, "count": 1000},
    {"type": 0, "id": 2370099, "count": 200},
    {"type": 0, "id": 10002, "count": 2},
    {"type": 0, "id": 12001, "count": 2},
]


def load(relative: str):
    path = REPO / relative
    return path, json.loads(path.read_text(encoding="utf-8"))


def load_or_empty(relative: str, default):
    path = REPO / relative
    if not path.exists():
        return path, default
    return path, json.loads(path.read_text(encoding="utf-8"))


def dump(path: pathlib.Path, data, indent: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=indent) + "\n",
                    encoding="utf-8", newline="\n")


def quest_id(round_no: int) -> str:
    return str(EVENT_ID * 1000 + round_no)


def quest_rows() -> dict:
    _, reviewed = load(TABLES["quests"][0])
    template = dict(QUEST_TEMPLATE)
    reference = reviewed.get("700100001")
    if isinstance(reference, dict):
        for field in QUEST_REWARD_FIELDS:
            if field in reference:
                template[field] = reference[field]
    rows = {}
    for round_no in range(1, ROUNDS + 1):
        row = copy.deepcopy(template)
        row["rushEventId"] = EVENT_ID
        row["rushEventFolderId"] = FOLDER_ID
        row["rushEventRound"] = round_no
        rows[quest_id(round_no)] = row
    return rows


def folder_rows(folders: dict) -> dict:
    reference = (folders.get("700100") or {}).get(str(FOLDER_ID))
    rewards = copy.deepcopy(reference if isinstance(reference, list) else FOLDER_REWARDS)
    # folder 2 是原生无尽占位：深渊事件必须给出空数组，否则客户端会去读它。
    return {str(FOLDER_ID): rewards, "2": []}


def rogue_rows(rogue: dict) -> dict:
    events = rogue.setdefault("events", {})
    reference = events.get("700100")
    if not isinstance(reference, dict):
        raise SystemExit("rogue_event.json 缺少 700100 参考条目，无法确定重逢的逐层掉落口径")
    row = copy.deepcopy(reference)
    row["rounds"] = ROUNDS
    # EX 的 30 层正好覆盖重逢的层号区间，逐层掉落直接沿用 EX 的口径。
    return row


def check() -> list[str]:
    errors: list[str] = []
    _, leaders = load(LEADERS)
    rounds = leaders.get("rounds")
    if rounds != ROUNDS:
        errors.append(f"{LEADERS}: rounds={rounds}，期望 {ROUNDS}")

    # 受审任务表必须保持原样：多一行就会让所有 rush_event 内容定义失配。
    reviewed_path, reviewed = load(TABLES["quests"][0])
    polluted = sorted(key for key in reviewed if str(key).startswith(str(EVENT_ID)))
    for key in polluted:
        errors.append(f"{reviewed_path.name} 含 {key}：受审表被污染，请搬到 {REUNION_QUESTS[0]}")

    reunion_path, reunion = load_or_empty(REUNION_QUESTS[0], None)
    if reunion is None:
        errors.append(f"{REUNION_QUESTS[0]} 不存在，先跑 --emit")
        return errors
    if reunion.get("event_id") != EVENT_ID:
        errors.append(f"{REUNION_QUESTS[0]}: event_id={reunion.get('event_id')}")
    if reunion.get("rounds") != ROUNDS:
        errors.append(f"{REUNION_QUESTS[0]}: rounds={reunion.get('rounds')}，期望 {ROUNDS}")
    quests = reunion.get("quests") or {}
    if len(quests) != ROUNDS:
        errors.append(f"{REUNION_QUESTS[0]}: 有 {len(quests)} 行，期望 {ROUNDS}")
    for round_no in range(1, ROUNDS + 1):
        key = quest_id(round_no)
        row = quests.get(key)
        if not isinstance(row, dict):
            errors.append(f"{REUNION_QUESTS[0]} 缺 {key}（第 {round_no} 层）")
            continue
        if row.get("rushEventId") != EVENT_ID:
            errors.append(f"{key}: rushEventId={row.get('rushEventId')}")
        if row.get("rushEventFolderId") != FOLDER_ID:
            errors.append(f"{key}: rushEventFolderId={row.get('rushEventFolderId')}")
        if row.get("rushEventRound") != round_no:
            errors.append(f"{key}: rushEventRound={row.get('rushEventRound')}")
        if key in reviewed:
            errors.append(f"{key} 同时存在于受审任务表与重逢任务表，会重复登记")

    _, folders = load(TABLES["folders"][0])
    folder = (folders.get(str(EVENT_ID)) or {}).get(str(FOLDER_ID))
    if not isinstance(folder, list) or not folder:
        errors.append(f"rush_event_quest_folder.json: {EVENT_ID} folder {FOLDER_ID} 缺失或为空")
    if (folders.get(str(EVENT_ID)) or {}).get("2") != []:
        errors.append(f"rush_event_quest_folder.json: {EVENT_ID} 缺少 folder 2 空数组")

    _, rogue = load(TABLES["rogue"][0])
    event = (rogue.get("events") or {}).get(str(EVENT_ID))
    if not isinstance(event, dict):
        errors.append(f"rogue_event.json: events.{EVENT_ID} 缺失")
    elif event.get("rounds") != ROUNDS:
        errors.append(f"rogue_event.json: events.{EVENT_ID}.rounds={event.get('rounds')}，期望 {ROUNDS}")
    return errors


def emit() -> list[str]:
    changed: list[str] = []

    rows = quest_rows()
    path, reunion = load_or_empty(REUNION_QUESTS[0], None)
    desired = {"event_id": EVENT_ID, "folder_id": FOLDER_ID, "rounds": ROUNDS,
               "quests": {key: rows[key] for key in sorted(rows)}}
    if reunion != desired:
        dump(path, desired, REUNION_QUESTS[1])
        changed.append(f"{REUNION_QUESTS[0]}: {len(rows)} 层")

    path, folders = load(TABLES["folders"][0])
    if str(EVENT_ID) not in folders:
        folders[str(EVENT_ID)] = folder_rows(folders)
        dump(path, folders, TABLES["folders"][1])
        changed.append(f"{TABLES['folders'][0]}: +{EVENT_ID}")

    path, rogue = load(TABLES["rogue"][0])
    if str(EVENT_ID) not in (rogue.get("events") or {}):
        rogue["events"][str(EVENT_ID)] = rogue_rows(rogue)
        dump(path, rogue, TABLES["rogue"][1])
        changed.append(f"{TABLES['rogue'][0]}: +events.{EVENT_ID}")

    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="只校验重逢的表是否已登记")
    parser.add_argument("--emit", action="store_true", help="写入缺失的条目（幂等）")
    args = parser.parse_args()
    if not args.check and not args.emit:
        parser.error("需要 --check 或 --emit")

    if args.emit:
        changed = emit()
        if changed:
            for line in changed:
                print(f"[emit] {line}")
        else:
            print("[emit] 已是登记状态，无改动")

    errors = check()
    if errors:
        for line in errors:
            print(f"[error] {line}")
        return 1
    print(f"[check] 通过：{EVENT_ID} 的 {ROUNDS} 层已登记（folder {FOLDER_ID}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
