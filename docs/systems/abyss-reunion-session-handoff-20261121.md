# 深渊连战「重逢」二期 —— 会话交接（2026-11-21）

> 给**在测试服做内容**的另一个会话看。
> 一句话：第 3、4 步（30 层资源 + 服务端接线）已经做完并验证，**第 5 步「测试服 18001 实测」卡在客户端实机**——那部分只能由你那边跑，本会话没有测试服、没有 `.env`、也没有客户端。
> 原始需求与设计表见 `docs/systems/abyss-reunion-handoff.md`（下文简称「老交接文档」），本文件是它的**执行层补充**：文件在哪、怎么跑、哪些坑别踩、跑完回传什么。

---

## 0 现在的状态

| §9 步骤 | 状态 | 证据 |
| --- | --- | --- |
| 1 设计表校验 | ✅ | `wf_abyss_reunion.py --check`：30 层通过，26 条告警全部预期 |
| 2 队长/副标题产物 | ✅ | 与老交接文档 §3 的 30 行逐字段比对 0 差异 |
| 3 楼层资源 + 客户端补丁 | ✅ | 补丁 16 成员 / 4,116,718 B / sha256 `3f94d7f0…`；重跑字节一致 |
| 4 服务端接线（事件 700102） | ✅ | `tsc --noEmit` exit 0；四个套件 42 例全绿 |
| 5 测试服 18001 实测 | ⛔ **卡在客户端** | 见 §6、§7 |

事件号已定为 **700102**（不是 700099 的第三档 folder，理由见 §2）。

### 0.1 ⚠️ 版本号冲突（2026-11-21 晚新增，必须先读）

写这份文档时测试服客户端是 **1.4.356**，所以本包是 `1.4.356 → 1.4.358`（单跳）与 `1.4.357 → 1.4.358`（连跳）两版。

**但当晚测试服已经推进到 1.4.368**（一串角色平衡与副本边：水杰拉德 1.4.357/358/359/360、光杰拉德 1.4.361/362、八岐血量 1.4.363、南瓜王伤害 1.4.364、回退与超集刷新 1.4.365/366/367、合并重发 1.4.368）。

后果：`getRequiredPatchArchives()` 只发「版本 > 客户端当前 res_ver」的边，客户端已经是 1.4.368 时，一条 `…-1.4.358-…` 的边既不会被要求下载也不会被应用——**塔的客户端表永远到不了平板**。

所以铺包时**不要**用 `--base-version 1.4.356`，改成：

```powershell
python tools/stage-reunion-deploy.py --target C:\startpoint-cn-test --base-version 1.4.368 --reset-marks
python tools/stage-reunion-deploy.py --target C:\startpoint-cn-test --base-version 1.4.368 --apply --reset-marks
```

它会生成 `pinball-1.4.368-1.4.369-1-reunion-tower.zip`、条目版本 `1.4.369`、`cdn_version` → 1.4.369。包内容与 `3f94d7f0…` 逐字节相同（补丁装的是绝对表数据，与起点版本无关），指纹仍是 `7376b388211bbc0d5ccd1a832864cd950210765e8018b6cfacd8ff357a72b1f8`。

`out/abyss-reunion/reunion-deploy-bundle.zip`（4,313,239 B）里装的是旧的那份 `1.4.356→1.4.358`，直接解压铺包会踩上面这个坑——要么重新生成便携包，要么手工把包名与清单版本改成 1.4.368/1.4.369。

**规则：`--base-version` 必须等于客户端当前的 `res_ver`，每加一条边就得重出一次。**

当晚继续推了 1.4.369（画龙）、1.4.370（南瓜爆炸归零）、1.4.371 之后，客户端会走到 1.4.371，`…-1.4.368-1.4.369-…` 又会被跳过。

**已生成好的一份（2026-11-21 19:55，可直接用，基准 1.4.371）**：

```text
out/abyss-reunion-1372/patch/pinball-1.4.371-1.4.372-1-reunion-tower.zip
  4,116,718 B
  sha256 3f94d7f0b8c9969ade141000c39a7a547e22f56ef1ec7aeb2990033390b131e0   ← 内容与旧包逐字节相同
out/abyss-reunion-1372/manifest-fragment.json                                 ← 条目版本已写 1.4.372
```

早前那份 `out/abyss-reunion-1369/…1.4.368-1.4.369…` 只在客户端仍停在 1.4.368 时有用，现在已作废。

生成命令（`--check` 已通过：30 层血量与副标题回读一致）：

```powershell
python -B wf_abyss_reunion_patch.py --emit --version 1.4.372 --base-version 1.4.371 `
  --out D:\dsh-work\repos\startpoint-cn\out\abyss-reunion-1372
```

铺包脚本仍可用（它会自己重新生成同名包），上面的产物只是给「不想跑脚本、想手工丢两个文件」的场合准备。

---

## 1 文件地图（最重要的部分）

所有路径相对仓库根 `D:\dsh-work\repos\startpoint-cn`。

### 1.1 服务端源码（改过的）

| 文件 | 改了什么 | 关键行 |
| --- | --- | --- |
| [`src/lib/abyss-modes.ts`](../../src/lib/abyss-modes.ts) | 新增 `ABYSS_REUNION_EVENT_ID = 700102`；`ABYSS_EVENT_IDS` 收进去；新增 `abyssFiniteRounds()`、`isAbyssReunionEvent()`、`isAbyssReunionQuest()` | 5、6–8、21、35、39 |
| [`src/lib/abyss-time-revision.ts`](../../src/lib/abyss-time-revision.ts) | `isAbyssFiniteQuest` 用 `abyssFiniteRounds()` 收口（700099 是 98 层，EX/重逢是 30 层） | 12 |
| [`src/data/domains/abyss-time-revision.ts`](../../src/data/domains/abyss-time-revision.ts) | 计时 revision 的区间上界改用 `abyssFiniteRounds()` | 31、41 |
| [`src/lib/abyss-reunion-leaders.ts`](../../src/lib/abyss-reunion-leaders.ts) | **新文件**。队长表加载 + `assertAbyssReunionLeader(questId, roster)`（`party === null` 自然 fail closed） | 13、28、37、41、53 |
| [`src/lib/abyss-reunion-quests.ts`](../../src/lib/abyss-reunion-quests.ts) | **新文件**。自有任务表 → `BattleQuest`；`rushQuestSync()` 先查重逢行再回落到 `getQuestFromCategorySync` | 35、38、43、63 |
| [`src/routes/api/rushEvent.ts`](../../src/routes/api/rushEvent.ts) | 内容闸门豁免 `rushEventEntryOpen()`；`/summary`、`/select_folder`、`/battle/start` 接队长校验，失败回 4050 | 81、86、89、262、763、775、850、857、897 |
| [`src/routes/api/singleBattleQuest.ts`](../../src/routes/api/singleBattleQuest.ts) | 关卡查询改走 `rushQuestSync`（结算走这里） | 22、377、698 |
| [`src/routes/api/questUnlock.ts`](../../src/routes/api/questUnlock.ts) | 同上，关卡解锁校验 | 7、60 |

**没动、也不能动的**：[`assets/rush_event_quest.json`](../../assets/rush_event_quest.json)、[`src/lib/assets.ts`](../../src/lib/assets.ts)、[`assets/content_catalog.json`](../../assets/content_catalog.json)。原因见 §5「受审目录 sha256 死锁」。

### 1.2 数据表

| 文件 | 内容 |
| --- | --- |
| [`assets/abyss-reunion/abyss_reunion_leaders.json`](../../assets/abyss-reunion/abyss_reunion_leaders.json) | 30 层队长表（12,378 B）：`event_id` / `folder_id` / `rounds` / `leaders{"1".."30"}` / `subtitles` |
| [`assets/abyss-reunion/abyss_reunion_quests.json`](../../assets/abyss-reunion/abyss_reunion_quests.json) | **自有**任务表（10,118 B）：`700102001..030` 共 30 行，行结构照抄 `700100001` |
| [`assets/rush_event_quest_folder.json`](../../assets/rush_event_quest_folder.json) | 追加 `700102`：folder 1 四项奖励、folder 2 为空 |
| [`assets/rogue_event.json`](../../assets/rogue_event.json) | 追加 `events["700102"]`（克隆 700100，`rounds = 30`，缺它整塔上限会掉回两关） |
| [`assets/asset-patch/manifest.json`](../../assets/asset-patch/manifest.json) | **尚未**加 reunion 条目——铺包脚本会加（另一会话也在改这个文件，不要整文件重写） |

### 1.3 工具

| 工具 | 作用 | 典型用法 |
| --- | --- | --- |
| [`tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion.py`](../../tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion.py) | 读设计表 xlsx → 队长表/副标题 | `--check docs/systems/abyss-reunion-design-table.xlsx` |
| [`tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion_floors.py`](../../tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion_floors.py) | 把 30 个 Boss 解析成真实 field / 血量 / 等级 | `--check` / `--emit` |
| [`tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion_patch.py`](../../tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion_patch.py) | 生成客户端资源包，并回读校验 | `--check` / `--emit --base-version 1.4.356` |
| [`tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion_assets.py`](../../tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion_assets.py) | 登记服务端表（folder / rogue / 自有任务表） | `--check` / `--emit` |
| [`tools/stage-reunion-deploy.py`](../../tools/stage-reunion-deploy.py) | **铺包**：复制源码与表、装补丁、改清单、算指纹。默认只输出计划，`--apply` 才写盘 | 见 §6 |
| [`tools/verify-reunion-deployment.cjs`](../../tools/verify-reunion-deployment.cjs) | 部署自检九项，`--runtime` 会用真实代码验证指纹是否被接受 | `--root <部署根> --runtime` |
| [`tools/run-reunion-preflight.cjs`](../../tools/run-reunion-preflight.cjs) | 一条命令：tsc + 自检 + 三个用例套件，给 go/no-go | `--root <部署根>` |
| [`tools/inspect-reunion-run.cjs`](../../tools/inspect-reunion-run.cjs) | 跑完读库：每层实际用了哪个队长 | `--db <sqlite> --json` |
| [`tools/compute_reunion_revision.py`](../../tools/compute_reunion_revision.py) | 从补丁 zip 算 700102 的时间指纹 | `--patch <zip> --json` |

### 1.4 生成物（`out/` 是 TS 构建目录，别提交）

| 路径 | 内容 |
| --- | --- |
| `out/abyss-reunion/patch/pinball-1.4.357-1.4.358-1-reunion-tower.zip` | 补丁包，16 成员，4,116,718 B，sha256 `3f94d7f0b8c9969ade141000c39a7a547e22f56ef1ec7aeb2990033390b131e0` |
| `out/abyss-reunion/patch-test/patch/pinball-1.4.356-1.4.358-1-reunion-tower.zip` | **单跳版**（给 1.4.356 客户端用），内容与上面逐字节相同，只有文件名里的起点不同 |
| `out/abyss-reunion/patch/floor-details.json` | 30 层逐层明细（pick / clone / hp / 副标题 / 行号），排查「这一层为什么长这样」先看它 |
| `out/abyss-reunion/patch/README.md`、`report.json`、`resource-inventory.json`、`manifest-entry.json` | 补丁说明与机器可读清单 |
| `out/abyss-reunion/floor-plan.json` | 30 层解析结果（含候选与证据），要改某一层先看这里 |
| `out/abyss-reunion/PATCH-REPORT.md` | 补丁的人读报告 |
| `out/abyss-reunion/reunion-deploy-bundle.zip` | **便携包**（36 成员 / 4,313,239 B），拷到测试服解压即用 |
| `out/abyss-reunion/verify_patch_output.py`、`verify_emit.py`、`negtest_verify_deploy.py` | 独立复核脚本（后者是自检工具的负向测试，7 例） |

### 1.5 测试

| 文件 | 覆盖 |
| --- | --- |
| [`tests/abyss-reunion-tower.test.cjs`](../../tests/abyss-reunion-tower.test.cjs) | 11 例：建行、选层、错队长 4050、`party_id=1000` fail closed、可开可结算、跳层被拒、旧资源版本被拦 |
| [`tests/abyss-reunion-revision.test.cjs`](../../tests/abyss-reunion-revision.test.cjs) | 6 例：指纹合法性 / 不同值必抛 / disabled 时归零 / 一期不受影响 |
| [`tests/abyss-reunion-inspect.test.cjs`](../../tests/abyss-reunion-inspect.test.cjs) | 3 例：判读脚本的健康局 / 队长错 / 空库 |

### 1.6 文档

| 文件 | 用途 |
| --- | --- |
| [`docs/systems/abyss-reunion-handoff.md`](abyss-reunion-handoff.md) | 原始交接：设计决定、30 关设计表、服务端接线清单、§11 进度、**§12 测试服验证步骤（照它做）**、§12.1 观察清单、§12.2 既有失败 |
| [`docs/systems/abyss-reunion-design-table.xlsx`](abyss-reunion-design-table.xlsx) | 30 关设计表（唯一真源） |
| [`docs/systems/abyss-reunion-design.md`](abyss-reunion-design.md) | 设计说明 |
| 本文件 | 执行层交接（文件在哪、怎么跑、坑） |

---

## 2 设计决定（已定，别再重新讨论）

1. **新事件 700102**，不是给 700099 加第三档 folder。理由：folder 3 方案要把 questId 改成 `700099031..060`、进度与重置按 eventId 记账、`canStartAbyssQuestSync` 的 `round > 30` 会直接拒掉第 31 层、`resetLeaderboardCompetitionSync` 的 `folderId: 1` 是写死的；而「客户端能渲染第三难度标签」没有任何证据。代价是 700102 在客户端会落进通用 Rush 分类（逐层独立编队是否可用需实机验，见 §7）。
2. **血量按设计表走**（30 → 1000 亿非线性），不按一期的 20 → 100 亿压。
3. **第 16/17/30 层不封锁**是有意的，设计表里那三格写的是 `\`。
4. **Boss 以数字关卡 ID 为准**，场景 key 只当别名；`floor-plan.json` 里每条都带 `resolution`（`key` / `numeric-id` / `name`）与证据。
5. **队长锁在服务端**，不靠客户端拦。客户端只负责显示副标题（每层「本关队长：XXX（主位 1）」）。

---

## 3 服务端到底改了什么（给排障用）

1. **事件注册**：`ABYSS_EVENT_IDS` 加入 700102 后，`abyssEventFromQuest`（`Math.floor(questId / 1000)`）、计时 revision、排行榜、进度隔离全部按 eventId 自动生效，不需要另写分支。
2. **队长校验**：`battle/start` 在捕获出战名单之后、记账之前调 `assertAbyssReunionLeader`。队长不对 → `result_code 4050`，且**不落任何状态**。`party === null`（固定队伍、`party_id ∈ {1000,2000,3000,4000,9001,10000}`）同样 4050——这是防「换个方式绕过」。
3. **进度**：`canStartAbyssQuestSync` 对新塔走连续计数，第 1 层恒可开，之后要求前一层已记录出战队伍；跳层被拒。
4. **关卡查询**：`rushQuestSync` 优先查自有表，避免脏改 `src/lib/assets.ts`（见 §5）。
5. **内容闸门**：`content_catalog.json` 里没有 700102 这一行，`unknownContentDecision` 对 `rush_event` 一律返回 false → 整塔会被判「关闭」。所以新增了 `isAbyssReunionEvent()` 豁免，`rushEventEntryOpen()`、`requireRushClaim()`、两处 `isContentQuestOpenAt()` 都走它。

> ⚠️ 逐层纪录入口（`src/routes/cn/abyssRecords.ts:12`）**还没改**：正则 `^700(?:099|100)0\d{2}$` 不认 700102，且要求 revision 非空。这属于第 6 步，和客户端入口一起做。

---

## 4 客户端补丁

- 16 个成员：`rush_event` / `rush_event_quest_folder` / `rush_event_quest`（30 行 × 103 列，c98 场地、c95 等级、c3 副标题、c13 前置链、c69 队长属性、c82–85 奖励）、`field_data` + `zone`（每层 `mod_reunion_fN` / `mod_reunion_zN`）、`general_boss` / `boss_level` / `general_boss_variable` / `general_boss_state`、`standard_boss` + 3 份 ESDL（第 22/23/28 层血量在 `au[*].d.T1`）、`conductor` / `orochi` / `touyakiren_ceo`（第 13/15/17 层）。
- 不发 `event_list`（241 行里没有 rush 事件）、不发 folder 2、不发无尽层 99。
- 血量是**绝对值落表**，30 层回读相对误差 ≤ 1e-6。
- 可重现：改完工作树其它文件后重跑 `--emit`，sha256 仍是 `3f94d7f0…`。
- **版本链现状**：manifest 目前停在 `gerald-moon-nerf-1.4.357`（`cdn_version` 还是 1.4.356）。本补丁是 1.4.358；生成器 `wf_abyss_reunion_patch.py` 的 `--base-version` 默认 1.4.357，而铺包脚本 `stage-reunion-deploy.py` 的默认是 **1.4.356**（对应的单跳包在 `out/abyss-reunion/patch-test/`）。
  - 测试服客户端还是 **1.4.356** → 铺包时用 `--base-version 1.4.356`，装的是**单跳包**（同名内容，直接 1.4.356 → 1.4.358）。
  - 如果测试服已经把 1.4.357 装上了 → 用默认的 1.4.357 起点。
  - 两条边必须有一条连通，否则客户端拿不到本包。

---

## 5 受审目录 sha256 死锁（这次最大的坑）

`assets/content_catalog.json` 是一个被哈希链锁死的评审产物：

- 它对 `assets/rush_event_quest.json` 记录了 sha256；
- `src/lib/content-operations.ts:64-65` 还把 **`src/lib/assets.ts` 的哈希写死**在代码里（old `c106054a9be7…` / next `62261d5109f8…`）；
- 一旦对不上，**所有** rush 内容（包括在线的 700099 / 700100）会 409「客户端与服务端定义缺失、冲突或目录已过时」。

所以我们**不碰**这两个文件，把 700102 的任务行放进自有表 `assets/abyss-reunion/abyss_reunion_quests.json`，再由 `rushQuestSync()` 接进路由。

自检工具里放了两条守卫：受审表里出现 700102 行 → 直接 `[FAIL]`；同一行同时出现在两张表 → `[FAIL]`。

---

## 6 铺到测试服（照着做）

```bash
# 0) 把便携包拷到测试服（本会话没有测试服，这一步只能你做）
#    out/abyss-reunion/reunion-deploy-bundle.zip  →  测试服任意目录，解压

# 1) 在解压出来的目录里演练（不写盘），看计划对不对
python tools/stage-reunion-deploy.py --target C:\startpoint-cn-test --base-version 1.4.356 --reset-marks

# 2) 真写
python tools/stage-reunion-deploy.py --target C:\startpoint-cn-test --base-version 1.4.356 --apply --reset-marks

# 3) 补 .env 两行（漏了就是 11-15 那次全服事故：客户端 404 → 登录前弹「发生了意想不到的错误」）
LOCAL_PATCH_BASE_URL=<测试服自己的 http 地址>/patch
LOCAL_PATCH_FILES=<本补丁的 zip 文件名>

# 4) 一键预检：tsc + 自检 + 用例，末尾给 go/no-go
node tools/run-reunion-preflight.cjs --root C:\startpoint-cn-test

# 5) 起 18001（务必独立 DATA_DIR，绝不与正式服共用）
CN_LISTEN_PORT=18001 DATA_DIR=<测试专库> CN_WRITER_THREAD=0 node out/cn-server.js
```

铺包会做的事：覆盖 12 个源码/表文件、**只追加** 700102 到 `rogue_event.json` 与 `rush_event_quest_folder.json`（不整文件重写，因为另一个会话也在改）、装补丁进 `assets/asset-patch/active/`、按 id `abyss-reunion-tower-1.4.358` 更新清单条目、`cdn_version` → 1.4.358、指纹现算后写入 `rush_tower_resets` 与 `quest_time_revisions`。

**700102 的时间指纹 = `7376b388211bbc0d5ccd1a832864cd950210765e8018b6cfacd8ff357a72b1f8`**（两处必须同值，否则第一次读塔就抛 `Invalid tower reset marker`）。

---

## 7 跑的时候注意（客户端侧硬风险）

1. **必须先让客户端把资源更到 1.4.358 再进塔**。装了指纹后，`isStaleAbyssClient` 会把旧 `res_ver` 判成过期，回 4050 + `asset_update`。
2. **逐层独立编队**：700102 在客户端会落到通用 Rush 分类 4，能不能「每层换不同队长」只有实机能验。若第 2 层起 `battle/start` 一直 4050，大概率是复用上一层队伍被客户端限制——把现象记下来。
3. **入口可见性**：老交接文档提过，事件入口是资源包驱动的前向补丁隐藏的；700102 的入口条目属于第 6 步，本包**不一定**会让客户端多出一个入口。看到「入口没出现」先别当成 bug，先记录（§8 第 1 项）。
4. `candidate_only` 字段服务端代码里没人读——条目 enabled + zip 在 `active/` 就等于发布了。

---

## 8 跑完请回传这几项

老交接文档 §12.1 有完整清单，核心是：

1. 客户端**入口数量与难度标签**（塔里出现几个「深渊连战」、有没有新标签）；
2. 每层的 `party_id` 是否同一个（逐层独立编队是否真的可用）；
3. `players_parties` 里这些队伍的 `category`；
4. 客户端资源版本是否确实变成 1.4.358；
5. **逐层纪录页**能否打开（现在预期打不开，属于第 6 步）；
6. `node tools/inspect-reunion-run.cjs --db <测试库> --json` 的输出。

判读脚本的推论很直接：**只要第 2 层起记录的队长都等于设计表，就说明客户端确实允许逐层换队长**——复用队长会被 4050 拒掉，那行根本不会落库。

---

## 9 还没做 / 等人拍板

| 事项 | 说明 |
| --- | --- |
| §9 第 6 步 | 700102 入口条目；`src/routes/cn/abyssRecords.ts` 的正则扩到 700102 |
| ↳ 已完成一半 | 正则已改成 `^700(?:099\|100\|102)0\d{2}$`，同时把 `getQuestFromCategorySync(24, …)` 换成 `rushQuestSync(24, …)`（700102 的任务行在自有表里，用旧解析器会直接 404）。`NODE_OPTIONS=--max-old-space-size=8192 npx tsc --noEmit` exit 0。**入口条目仍未做**。 |
| `content_resource_source` 重捕 | 本包改了 `rush_event.orderedmap` 与 `rush_event_quest.orderedmap`，两者都在 `assets/content_resource_source.json` 里。发布前必须跑 `node tools/capture-content-resource-source.cjs` 重捕，否则服务端会抛 `Content business definitions changed; review required` |
| 指纹入清单 | 测试服靠 `stage-reunion-deploy.py --reset-marks` 临时补；**正式服**发布前要写进 manifest 对应 patch 条目 |
| 第 4/6/24 层 Boss 等级 | 第 4 层设计等级 68，但血量换算档只有 {79,80,89,90,99,100}，已按 79 档反解并把 c95 落 79；第 6/24 层官方就是 80，`level_verified:false` 只是 Boss 等级表缺行的保守标记。**第 4 层需要人工确认** |
| commit 拆分 | 提过一版（`feat(abyss-reunion):` 补丁与工具、`feat(abyss-reunion):` 服务端接线、`docs:` 文档），未获答复 |

---

## 10 环境与坑（踩过的）

- `tsc` 默认 2GB 堆必 OOM：必须 `NODE_OPTIONS=--max-old-space-size=8192 npx tsc`（`run-reunion-preflight.cjs` 已自动注入）。
- 测试跑的是 `out/*.js`，改完源码**必须重新编译**再跑测试。
- 本机没有 `unzip`，解包用 `python -c "import zipfile; zipfile.ZipFile(...).extractall(...)"`。
- `/tmp` 在 python / node / bash 里解析不一致，临时目录一律放 `out/_*`。
- MSYS 的 `taskkill //PID` 会被路径转换搞坏，杀进程用 `powershell -NoProfile -Command "Stop-Process -Id <pid> -Force"`。
- Windows 下 python 调子进程必须 `encoding="utf-8", errors="replace"`，否则 gbk 解码炸。
- 写 JSON 表时 `ensure_ascii=False` + 原 indent（quests 1、folders 2、rogue 2）才能做到 diff 里只有新增段。
- 测试里 `app.inject` 的 `headers` 必须是**顶层选项**，塞进 payload 不生效（第一版就这么假绿过）。

---

## 11 已知的「红」，不是你的问题

- `tests/abyss-floor-records.test.cjs`「real finish updates global only…」→ 400 `No active quest to finish.`（既有失败，与本改动无关）
- `tests/content-exact-definition.test.cjs` 6 例：用例冻结 `exact.length === 1056`，而当前目录里是 1173（分支合入后目录变新）

两个都已用「还原原文件 + 重编译」复现过，确认是既有状态。
