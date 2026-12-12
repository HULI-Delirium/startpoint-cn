#!/usr/bin/env python3
"""把深渊连战「重逢」(700102) 的改动铺到测试服/正式服目录里。

    # 先看要动哪些文件（不写盘）
    python -B tools/stage-reunion-deploy.py --target C:/startpoint-cn-test

    # 真的铺
    python -B tools/stage-reunion-deploy.py --target C:/startpoint-cn-test --apply

    # 只铺服务端代码与数据，不装客户端补丁
    python -B tools/stage-reunion-deploy.py --target ... --apply --no-patch

为什么要脚本：这次改动跨了四类落点——(1) 8 个 .ts 源文件、(2) 自己的两张资源表、
(3) 两张**共享表**里的追加项（rogue_event / rush_event_quest_folder）、(4) 客户端补丁
（zip + manifest 条目）。漏任何一处，启动都不会报错，只有玩家点到那一层才炸。

补丁版本口径：zip 内容永远是「当前 master store（1.4.356）→ 本补丁」的差分，
文件名里的 base 只是标签。测试服客户端是 1.4.356，所以**测试服要用单跳包**
`pinball-1.4.356-1.4.358-…`（`--base-version 1.4.356` 生成），否则客户端要先有
1.4.357 才能拿到塔。正式服按排队顺序用 `pinball-1.4.357-1.4.358-…`。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EVENT = 700102
PATCH_ID = "abyss-reunion-tower-1.4.358"
PATCH_VERSION = "1.4.358"

# 服务端代码与自有数据：整文件覆盖
COPY_FILES = [
    "src/lib/abyss-modes.ts",
    "src/lib/abyss-time-revision.ts",
    "src/lib/abyss-reunion-leaders.ts",
    "src/lib/abyss-reunion-quests.ts",
    "src/data/domains/abyss-time-revision.ts",
    "src/routes/api/rushEvent.ts",
    "src/routes/api/singleBattleQuest.ts",
    "src/routes/api/questUnlock.ts",
    "src/routes/cn/abyssRecords.ts",
    "assets/abyss-reunion/abyss_reunion_leaders.json",
    "assets/abyss-reunion/abyss_reunion_quests.json",
    "tests/abyss-reunion-tower.test.cjs",
    "tests/abyss-reunion-revision.test.cjs",
    "tests/abyss-reunion-inspect.test.cjs",
    "tools/verify-reunion-deployment.cjs",
    "tools/run-reunion-preflight.cjs",
    "tools/inspect-reunion-run.cjs",
    "tools/compute_reunion_revision.py",
]

# 共享表：只允许追加 700102 条目，不能整文件覆盖（别的会话也在改）
MERGE_FILES = [
    "assets/rogue_event.json",
    "assets/rush_event_quest_folder.json",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump(path: Path, data, indent: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8")


def mod_tool_closure(roots: list[str]) -> list[str]:
    """compute_reunion_revision.py 依赖 wf_quest_lib，而后者又拖一串兄弟模块；只打包真正用到的。"""
    import ast

    base = "tools/fantasy-gauntlet-mod-tools"
    available = {f.stem: f for f in (REPO / base).glob("*.py")}
    seen: set[str] = set()
    todo = list(roots)
    while todo:
        stem = todo.pop()
        if stem in seen or stem not in available:
            continue
        seen.add(stem)
        tree = ast.parse(available[stem].read_text(encoding="utf-8", errors="replace"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                todo.extend(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                todo.append(node.module.split(".")[0])
    return [f"{base}/{stem}.py" for stem in sorted(seen)]


def write_bundle(bundle_path: Path, base_version: str, patch_root: Path | None) -> None:
    """打一个「镜像仓库布局」的 zip：解压到任意目录后在那边直接跑本脚本即可。"""
    zip_path, _ = plan_patch(base_version, patch_root)
    files = list(dict.fromkeys(list(COPY_FILES) + list(MERGE_FILES) + [
        "tools/stage-reunion-deploy.py",
    ] + mod_tool_closure(["wf_quest_lib"])))
    missing = [rel for rel in files if not (REPO / rel).is_file()]
    if missing:
        raise SystemExit(f"这些文件不在仓库里，无法打包：{missing}")
    bundle_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(bundle_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            zf.write(REPO / rel, rel)
        zf.write(zip_path, f"out/abyss-reunion/patch/{zip_path.name}")
    print(f"[bundle] {bundle_path}（{bundle_path.stat().st_size:,} B，{len(files) + 1} 个文件）")
    print("[bundle] 在测试服上：")
    print(f"  1. unzip {bundle_path.name} -d _reunion_stage")
    print("  2. python -B _reunion_stage/tools/stage-reunion-deploy.py --target C:/startpoint-cn-test --apply --reset-marks")


def reunion_revision(zip_path: Path) -> str:
    """指纹必须由补丁里的 rush_event_quest 楼层算出，不能手填（见 compute_reunion_revision.py）。"""
    proc = subprocess.run(
        [sys.executable, "-B", str(REPO / "tools/compute_reunion_revision.py"),
         "--patch", str(zip_path), "--json"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    payload = None
    for line in reversed((proc.stdout or "").splitlines()):
        line = line.strip()
        if line.startswith("{") and '"revision"' in line:
            payload = json.loads(line)
            break
    if payload is None or not payload.get("revision"):
        raise SystemExit(f"算 700102 指纹失败：\n{proc.stdout}\n{proc.stderr}")
    return payload["revision"]


def plan_patch(base_version: str, patch_root: Path) -> tuple[Path, dict]:
    name = f"pinball-{base_version}-{PATCH_VERSION}-1-reunion-tower.zip"
    candidates = [
        patch_root / "patch" / name,
        REPO / "out/abyss-reunion/patch" / name,
        REPO / "out/abyss-reunion/patch-test/patch" / name,
    ]
    for item in candidates:
        if item.is_file():
            entry_path = item.parent.parent / "manifest-fragment.json"
            entry = load(entry_path)["entry"] if entry_path.is_file() else None
            return item, entry
    raise SystemExit(
        f"找不到补丁包 {name}。先跑：\n"
        f"  python -B tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion_patch.py --emit "
        f"--base-version {base_version} --version {PATCH_VERSION} --out out/abyss-reunion/patch-{base_version}"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, default=None, help="目标部署根（要有 src/ assets/）")
    parser.add_argument("--apply", action="store_true", help="真的写盘（默认只列计划）")
    parser.add_argument("--no-patch", action="store_true", help="不装客户端补丁（只铺服务端）")
    parser.add_argument("--base-version", default="1.4.356",
                        help="测试服 1.4.356（单跳）；正式服排队时用 1.4.357")
    parser.add_argument("--patch-root", type=Path, default=REPO / "out/abyss-reunion/patch-test")
    parser.add_argument("--bundle", type=Path, default=None,
                        help="把铺包所需的全部文件打成 zip，供另一台机器（测试服）解压后执行")
    parser.add_argument("--reset-marks", action="store_true",
                        help="同时补 rush_tower_resets/quest_time_revisions 标记（发布前必须）")
    args = parser.parse_args()

    if args.bundle is not None:
        write_bundle(args.bundle, args.base_version, args.patch_root)
        return 0
    if args.target is None:
        parser.error("--target 是必需的（除非只用 --bundle）")
    # 指纹先算：算不出来就整体中止，绝不留下半装状态
    revision = reunion_revision(plan_patch(args.base_version, args.patch_root)[0]) if args.reset_marks else None

    target: Path = args.target.resolve()
    if not (target / "src").is_dir() or not (target / "assets").is_dir():
        raise SystemExit(f"{target} 看起来不像部署根（缺 src/ 或 assets/）")

    todo: list[str] = []
    warnings: list[str] = []

    # 1) 整文件覆盖
    for rel in COPY_FILES:
        src = REPO / rel
        dst = target / rel
        if not src.is_file():
            warnings.append(f"源文件缺失，跳过：{rel}")
            continue
        state = "相同" if dst.is_file() and sha256(dst) == sha256(src) else ("新增" if not dst.is_file() else "覆盖")
        todo.append(f"{state} {rel}")
        if args.apply:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    # 2) 共享表追加
    for rel in MERGE_FILES:
        src, dst = REPO / rel, target / rel
        source = load(src)
        current = load(dst) if dst.is_file() else {}
        if rel.endswith("rogue_event.json"):
            key = str(EVENT)
            bucket = source.get("events", source)
            value = bucket[key]
            holder = current.setdefault("events", {}) if "events" in current or "events" in source else current
            if key in holder:
                todo.append(f"已有 {rel} → {key}（不重复写）")
            else:
                holder[key] = value
                todo.append(f"追加 {rel} → events[{key}]（rounds={value.get('rounds')}）")
                if args.apply:
                    if not dst.is_file():
                        warnings.append(f"目标缺 {rel}，拒绝写回源仓库；请先同步基表")
                    else:
                        dump(dst, current, 2)
        else:
            key = str(EVENT)
            value = source[key]
            if key in current:
                todo.append(f"已有 {rel} → {key}（不重复写）")
            else:
                current[key] = value
                todo.append(f"追加 {rel} → [{key}]（folder 1 奖励 {len(value.get('1', []))} 项）")
                if args.apply:
                    if not dst.is_file():
                        warnings.append(f"目标缺 {rel}，拒绝写回源仓库；请先同步基表")
                    else:
                        dump(dst, current, 2)

    # 3) 补丁
    if not args.no_patch:
        zip_path, entry = plan_patch(args.base_version, args.patch_root)
        active = target / "assets/asset-patch/active"
        manifest_path = target / "assets/asset-patch/manifest.json"
        if not manifest_path.is_file():
            warnings.append("目标没有 assets/asset-patch/manifest.json，跳过补丁安装")
        else:
            manifest = load(manifest_path)
            patches = manifest.setdefault("patches", [])
            clash = [
                p for p in patches
                if p.get("enabled") and p.get("type") == "patch"
                and p.get("version") not in (args.base_version, PATCH_VERSION)
                and p.get("depends_on") == args.base_version
            ]
            if clash:
                warnings.append(
                    f"base {args.base_version} 上还有别的补丁在同一跳：{[p.get('id') for p in clash]}；"
                    f"客户端会把它们一起下下来，验收时注意区分"
                )
            if entry is None:
                entry = {
                    "id": PATCH_ID, "type": "patch", "name": "深渊连战·重逢 30 层塔（700102）",
                    "version": PATCH_VERSION, "depends_on": args.base_version, "enabled": True,
                    "archive": zip_path.name, "archive_size": zip_path.stat().st_size,
                }
            entry = dict(entry)
            entry["depends_on"] = args.base_version
            entry["archive"] = zip_path.name
            entry["archive_size"] = zip_path.stat().st_size
            entry.setdefault("archive_integrity", [])
            for item in entry["archive_integrity"]:
                if item.get("name") == zip_path.name:
                    item["sha256"] = sha256(zip_path)
                    item["size"] = zip_path.stat().st_size
            existing = next((p for p in patches if p.get("id") == entry["id"]), None)
            if existing:
                todo.append(f"清单里已有 {entry['id']}，按本次包更新")
                if args.apply:
                    existing.update(entry)
            else:
                todo.append(f"追加清单条目 {entry['id']}（{entry['archive']}，depends_on {args.base_version}）")
                if args.apply:
                    patches.append(entry)
            if manifest.get("cdn_version") != PATCH_VERSION:
                todo.append(f"cdn_version {manifest.get('cdn_version')} → {PATCH_VERSION}")
                if args.apply:
                    manifest["cdn_version"] = PATCH_VERSION
            if args.apply:
                dump(manifest_path, manifest, 2)
                active.mkdir(parents=True, exist_ok=True)
                shutil.copy2(zip_path, active / zip_path.name)
            todo.append(f"安装 {zip_path.name}（{zip_path.stat().st_size} B）→ assets/asset-patch/active/")

            if args.reset_marks:
                marker = entry.setdefault("rush_tower_resets", {})
                marker[f"rush:{EVENT}"] = revision
                entry.setdefault("quest_time_revisions", {})[f"rush:{EVENT}"] = revision
                todo.append(f"补重置标记 rush_tower_resets/quest_time_revisions[rush:{EVENT}] = {revision[:16]}…")
                if args.apply:
                    dump(manifest_path, manifest, 2)

    # 4) 报告
    print(f"部署根：{target}")
    print(f"模式：{'写盘' if args.apply else '演练（加 --apply 才写）'}")
    for line in todo:
        print(f"  - {line}")
    for line in warnings:
        print(f"[warn] {line}")
    print("\n下一步（在部署根里执行）：")
    print("  NODE_OPTIONS=--max-old-space-size=8192 npx tsc")
    print(f"  node tools/verify-reunion-deployment.cjs --root {target}")
    print("  node --test tests/abyss-reunion-tower.test.cjs")
    print("  然后按 docs/systems/abyss-reunion-handoff.md §12 跑客户端八步")
    return 0


if __name__ == "__main__":
    sys.exit(main())
