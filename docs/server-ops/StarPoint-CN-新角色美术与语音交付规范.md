# StarPoint CN 新角色美术与语音资产交付规范

版本 v1.0 · 2026-11-07 · 适用：`startpoint-cn` 正式服（资源链 1.4.356）与测试服
存放位置：`D:\dsh-work\repos\startpoint-cn\docs\server-ops\`（与《StarPoint-CN-服务器运营指导书》同目录；**收到交付包 / 制作新角色前必读**）
配套校验器：`D:\dsh-work\repos\startpoint-cn\docs\server-ops\tools\check_character_delivery.py`

---

## 0. 这份规范管什么

它只规定**素材交付的格式**，不规定"怎么做角色数据"。

- 读者 A：画师 / 配音 / 外包 → 按 §2–§7 交文件，跑一次校验器，PASS 即可交；
- 读者 B：制作方（你）→ 收到 PASS 的包后走 §9 的发布链，不需要再回来问尺寸；
- 不在这里的事：表键、AMF3、ATF 编码、补丁版本、CDN 落盘 —— 那些是制作方的活（§8 列了边界）。

一条铁律：**校验器不 PASS 的包不进制作流程**。历史上 90% 的返工都是尺寸差 1 px、白底没抠、MP3 是立体声这三类。

---

## 1. 交付物形态

一个 zip，解压后是**一个目录**，目录名 = `target_code`（角色在游戏里实际用的 `code_name`，小写下划线）。

```text
wind_spgirl_swim/                     ← = target_code，不要用中文/空格
├─ delivery.json                      ← 清单，见 §10（必须）
├─ request.md                         ← 需求单，见 §11（必须）
├─ ui/                                ← 27 张必要 PNG 里的 24 张 + 可选剧情图
├─ pixelart/                          ← 像素小人（推荐交拆帧，见 §4）
├─ voice/                             ← 语音（换语音才交，见 §6）
│  ├─ ally/  battle/  home/
│  └─ voice_map.csv
├─ battle/                            ← 主动技特效（只在"完全原创/重皮"时交）
└─ effect_request.md                  ← 特效策略说明（必须写，见 §5）
```

不允许出现：`__MACOSX/`、`.DS_Store`、`Thumbs.db`、`*.psd`、`*.ai`、`*.zip`（包中包）、
`新建文件夹`、中文文件名、`xxx - 副本.png`、`@2x`、空格。校验器直接判 FAIL。

为什么要这么严：文件最终会按 `SHA1(逻辑路径 + 盐)` 变成 40 位十六进制文件名的散文件，
路径里任何多一个字符都会变成"另一个资源"，客户端读不到就报**资源缺失 / 资源文件已损坏**。

---

## 2. 27 张必要 PNG（相对 `character/<target_code>/`）

表里"尺寸"写"同模板"的，指**必须与该角色参考包里的同名文件逐像素同画布**（客户端按固定坐标裁切，
尺寸一变就花屏）；写死数字的必须精确相等。

| # | 槽位（`ui/` 下） | 尺寸 | 必须透明 | 内容要求 |
|---|---|---|---|---|
| 1 | `full_shot_1440_1920_0.png` | 设计画布 1440×1920，可裁边 | 是 | 基础态全身立绘，武器/头发不被画布切掉 |
| 2 | `full_shot_1440_1920_1.png` | 同上 | 是 | 进化态全身立绘，与 1 同一人物、关键特征一致 |
| 3 | `skill_cutin_0.png` | **固定 1024×512** | 是 | 技能演出横图，主体两侧各留 ≥32px 安全边 |
| 4 | `skill_cutin_1.png` | **固定 1024×512** | 是 | 进化态横图 |
| 5 | `illustration_setting_sprite_sheet.png` | 同模板 | 是 | 插画图集，布局必须与 `.atlas` 一致 |
| 6 | `square_0.png` | 同模板 | 视模板 | 方形头像，脸居中，不留大片空白 |
| 7 | `square_1.png` | 同模板 | 视模板 | 同上 |
| 8 | `square_132_132_0.png` | **132×132** | 视模板 | 列表/编队方形头像 |
| 9 | `square_132_132_1.png` | **132×132** | 视模板 | 同上 |
| 10 | `square_round_95_95_0.png` | **95×95** | 是 | 圆角小头像，四角必须透明（不是白角） |
| 11 | `square_round_95_95_1.png` | **95×95** | 是 | 同上 |
| 12 | `square_round_136_136_0.png` | **136×136** | 是 | 圆角头像 |
| 13 | `square_round_136_136_1.png` | **136×136** | 是 | 同上 |
| 14 | `thumb_level_up_0.png` | 同模板 | 视模板 | 升级界面缩略 |
| 15 | `thumb_level_up_1.png` | 同上 | 视模板 | 同上 |
| 16 | `thumb_party_main_0.png` | 同模板 | 视模板 | 编队主位缩略 |
| 17 | `thumb_party_main_1.png` | 同上 | 视模板 | 同上 |
| 18 | `thumb_party_unison_0.png` | 同模板 | 视模板 | 编队副位（协力）缩略 |
| 19 | `thumb_party_unison_1.png` | 同上 | 视模板 | 同上 |
| 20 | `battle_control_board_0.png` | 同模板 | 是 | 战斗下方技能条立绘（半身） |
| 21 | `battle_control_board_1.png` | 同上 | 是 | 同上 |
| 22 | `battle_member_status_0.png` | 同模板 | 是 | 战斗队员状态小头像 |
| 23 | `battle_member_status_1.png` | 同上 | 是 | 同上 |
| 24 | `cutin_skill_chain_0.png` | 同模板 | 是 | 技能连锁 cut-in 头像 |
| 25 | `cutin_skill_chain_1.png` | 同上 | 是 | 同上 |
| 26 | `pixelart/sprite_sheet.png` | 见 §4 | 是 | 战斗像素动画 sheet |
| 27 | `pixelart/special_sprite_sheet.png` | 见 §4 | 是 | 特殊动作 sheet（★4/★5 获取演出） |

计数说明：上表 27 项 = 25 张 `ui/` + 2 张 `pixelart/`。若模板没有 `illustration_setting_sprite_sheet.png`
（部分老角色），该项可缺，校验器按参考包判"可选"。

**可选、不计入 27 项**（有剧情才交，不交不影响过门禁）：
`ui/episode_banner_0.png`、`ui/episode_banner_1.png`、`ui/story/*.png`、`voice/words/*`、`voice/login/*`。
**绝不要**为了"看起来完整"去复制别的角色的剧情图或台词。

---

## 3. PNG 技术规格（全部 27 张都适用）

| 项 | 要求 | 不合规后果 |
|---|---|---|
| 色彩类型 | 8-bit RGBA（color type 6）；不透明槽位允许 8-bit RGB（type 2） | 调色板 PNG（type 3）客户端解码后颜色错乱 |
| 位深 | 8 | 16-bit 直接读不出 |
| 交错 | 不允许（interlace=0） | 花屏 |
| 色彩空间 | sRGB，不嵌 ICC / iCCP / EXIF / XMP | 体积膨胀、部分机型偏色 |
| 预乘 | 不预乘 alpha（straight alpha） | 边缘发黑 |
| 命名 | 全小写、下划线、无空格 | 变成另一个资源 |
| 两形态 | `_0` 与 `_1` 必须同时存在，且同槽位同尺寸 | 进化态显示错位 |

透明规则：圆角头像（`square_round_*`）、立绘、cut-in、战斗 UI 的**四角 alpha 必须为 0**；
方形头像允许不透明背景（以参考包为准）。

---

## 4. 像素小人：交拆帧，别交 sheet

官方 `pixelart/sprite_sheet.png` 是"打包图 + 图集坐标"的结构，客户端靠 `.atlas` 里的 `(x,y,w,h,r)`
去切。所以：

- **推荐**交拆帧：`pixelart/normal/<模板帧名>.png`、`pixelart/special/<模板帧名>.png`，
  文件名对应参考包 atlas 里的帧名，姿势/画布边界/透明定位与模板一致 → 制作方重新去重、排版、重打 sheet 与 atlas；
- 也接受整张 `sprite_sheet.png` 替换，但必须**同尺寸同布局**（像素级），且同时交回**未改动的**
  `.atlas`；布局一变就必须走拆帧路线；
- 新增/删改动作时，必须另交一张表：动画名、帧顺序、每帧时长、循环方式（循环/单次/停留）、相对角色中心偏移。

图集预算（为什么不能随便放大）：

| 项 | 事实 |
|---|---|
| 战斗图集 | `layer0` / `layer1` 各 4096×4096，单元间 margin 2px |
| 官方尺寸 | 单角色中位 0.13 Mpx、最大 1.06 Mpx（500 人样本） |
| 红线 | 装箱失败区间 15.2–16.2 Mpx，失败即抛 `U_1d93f4` |
| 建议 | 新角色像素资源合计 **≤0.6 Mpx** 无感；>1.2 Mpx 会让后续每个角色都更接近临界点 |
| layer1 参考 | 官方常见 276×319 / 58×58 / 104×268 / 212×212 |

---

## 5. 主动技场上特效：必须显式选一种

`special_sprite_sheet` 里的 `special_land` / `special_pose` 是**获取演出**，`skill_ready` 是**蓄满动作**，
都不是主动技的场上特效。特效在 `battle/effect/<目录>/`，四件套：

```text
battle/effect/<目录>/<效果名>.parts.amf3.deflate
battle/effect/<目录>/<效果名>.timeline.amf3.deflate
battle/effect/<目录>/<目录名>.png
battle/effect/<目录>/<目录名>.atlas.amf3.deflate
```

交付时在 `effect_request.md` 里三选一，**不允许留空或靠文件名猜**：

1. **复用**：写"复用 <角色code> 的 <特效路径>"，最省事，新角色直接沿用原角色特效；
2. **重皮**：给模板特效 + 目标配色/纹理样张，动作和时序保持模板不变；
3. **完全原创**：给四件套，或给可复用骨架 + 与其 cell 对应的新贴图。仅有概念图或 GIF 不算。

---

## 6. 语音交付

### 6.1 什么时候要交

沿用模板语音 → 一条都不用交。换语音 → 按下表交，**可以少交**，缺的自动回退模板语音；
但交了的每一条都会进包，所以不许有半成品。

### 6.2 槽位与文件名（相对 `voice/`，默认 24 条）

| 类别 | 文件名 | 条数 | 场景 |
|---|---|---|---|
| 加入/进化 | `ally/join.mp3`、`ally/evolution.mp3` | 2 | 获得角色、进化演出 |
| 主页 | `home/home_0.mp3` … `home/home_9.mp3` | 10 | 主界面轮播（`CharacterVoiceLogic/createVoicePathMap`） |
| 战斗开始 | `battle/battle_start_0.mp3`、`battle_start_1.mp3` | 2 | 开场 |
| 技能 | `battle/skill_ready.mp3`、`battle/matched_skill_ready.mp3` | 2 | 蓄满 / 协力蓄满 |
| 技能释放 | `battle/skill_0.mp3` … `skill_3.mp3` | 4 | 主动技各档 |
| 弹射 | `battle/power_flip_0.mp3`、`power_flip_1.mp3` | 2 | 弹射 |
| 掉坑 | `battle/outhole_0.mp3`、`outhole_1.mp3` | 2 | 出界 |
| 胜利 | `battle/win_0.mp3`、`win_1.mp3` | 2 | 结算 |

条数不是宪法：以该角色的**参考包 `voice_slots.csv`** 为准（有的角色有第二形态额外槽位）。
交之前先跑校验器 `--init`，它会把参考包里的槽位列表抄到 `voice_map.csv`。

### 6.3 编码（可直接交源文件，制作方转码；也可自己转成游戏格式）

**可以直接交**：44.1 kHz / 16-bit / 单声道 WAV，或 FLAC，或 ≥192 kbps 单声道 MP3。
**游戏格式（最终态）必须是**：

| 项 | 要求 |
|---|---|
| 容器/编码 | MPEG-1 Layer III |
| 采样率 | 44100 Hz |
| 声道 | 单声道（mono） |
| 码率 | CBR，推荐 96 kbps（固定，不允许 VBR） |
| 头信息 | 无 Xing/Info/VBRI 帧；ID3v2 允许，ID3v1 建议去掉 |
| 填充 | 首帧前不允许有非零垃圾；ID3 之后若有零填充必须全零 |
| 往返 | 必须通过"标准 MP3 → 游戏存储态 → 标准 MP3"往返比对 |

导出器常见坑：ID3v2 声明长度之后带 2–133 字节纯零填充 —— 先确认**全零**且其后帧流严格可解析，
再裁掉；不要盲目裁首帧前字节。

### 6.4 `voice_map.csv`

```csv
file,slot,text,note
home/home_0.mp3,home,"今天的风不错呢。",
battle/skill_0.mp3,battle,"上吧！",
```
不写 `text` 也能过校验，但剧情/字幕接线要用，建议写。

---

## 7. 平台配对（制作方生成，但你得知道为什么不能只交一张）

- 技能 cut-in 的战斗真机读的是 **ATF**，不是 PNG；
- Android = ETC1（slot 2），iOS = **ETC2 RGBA（slot 3）**，**同一张源 PNG 各自独立编码**，
  11 级 mip；
- 禁止把 Android 的 ATF 复制到 iOS 目录，字节不同，iOS 会缺图标（详情页 `C8004`）；
- 交付方只交 `skill_cutin_{0,1}.png`（1024×512），ATF 由 `wf_atf` / `wf_ios_resource_audit.py` 生成与校验。

---

## 8. 谁负责什么（边界表）

| 产物 | 交付方 | 制作方 |
|---|---|---|
| 27 张 PNG、拆帧、语音、特效源 | ✅ 交 | 校验、裁切、重打包 |
| `delivery.json` / `request.md` | ✅ 交 | 复核 |
| 角色 ID、`code_name`、表键、玛纳板编号 | ❌ | ✅ 分配 |
| `.atlas` / `frame` / `timeline`（AMF3+deflate） | 仅"改动作且换布局"时交 JSON | ✅ 编码 |
| ATF（Android/iOS）、CDN 40 位文件名 | ❌ | ✅ |
| `manifest.json`、补丁边、SHA-256 清单 | ❌ | ✅ |
| 服务端镜像（`assets/*.json`）、发布/回滚包 | ❌ | ✅ |

---

## 9. 你的包通过之后会发生什么（7 步）

1. 制作方按 `delivery.json` 把每个逻辑路径映射成 `SHA1(路径 + 盐)` 的 40 位文件名
   （盐 `K6R9T9Hz22OpeIGEWB0ui6c6PYFQnJGy`；落盘 `production/<root>_upload/<前2位>/<后38位>`，
   root：`common→upload`、`medium→medium_upload`、`android→android_upload`、`ios→ios_upload`）；
2. 只把**与当前终态不同**的字节写进新版本边 `pinball-<from>-<to>-<序号>-<名字>.zip`（单包 ≤5 MiB，超了按序号拆）；
3. 登记 `assets/asset-patch/manifest.json`（`chain` + `archive_integrity`），旧边永不改写；
4. 12 张主表 + 立绘三表 + 玛纳板按"按键追加"合并，不整表覆盖；
5. 4 道门禁 + preflight；
6. 金丝雀（零拷贝克隆官方角色 + 邮件发角色）过列表/详情/编队/战斗/图鉴；
7. 正式服灰度 → 观察日志（`U0000 / C7050 / H400 / F1009 / C8601 / C2308 / C7101`）。

---

## 10. `delivery.json` 字段

校验器会自己填 `assets` 和 `checks`，**你只需要手填前 12 行**（`--init` 会生成模板）。

```json
{
  "schema": "sp-cn.character-delivery/1",
  "character_id": "149996",
  "target_code": "wind_spgirl_swim",
  "source_code": "wind_spgirl",
  "kind": "new",
  "template": { "character_id": "149985", "code": "wind_spgirl" },
  "rarity": 5,
  "element": "wind",
  "ranges": { "base": true, "awake": true },
  "effect_policy": "reuse",
  "effect_template": "wind_spgirl/battle/effect/skill_unique/wind_spgirl/wind_spgirl",
  "voice_policy": "replace",
  "license": "原创，画师 XXX，已授权国服私服使用",
  "notes": "泳装形态，武器换成水枪",
  "assets": [
    { "slot": "ui/square_132_132_0.png", "sha256": "…", "w": 132, "h": 132, "bytes": 12031 }
  ],
  "checks": { "status": "PASS", "errors": 0, "warnings": 0, "checked_at": "2026-11-07T16:00:00+08:00" }
}
```

`kind`：`new`（全新角色）/ `refresh`（已有角色换资源）。
`effect_policy`：`reuse` / `reskin` / `original`。
`voice_policy`：`reuse` / `replace`。

---

## 11. 自检：一条命令

> 校验器在 `docs\server-ops\tools\` 下；下面四条命令都在 `D:\dsh-work\repos\startpoint-cn\docs\server-ops\` 目录里执行（相对路径 `tools\check_character_delivery.py` 与全路径等价）。

```bat
:: 1) 生成骨架（含 delivery.json、request.md、voice_map.csv 模板、目录）
python tools\check_character_delivery.py D:\交付\wind_spgirl_swim --init

:: 2) 填完东西后校验（同时生成哈希清单与尺寸表）
python tools\check_character_delivery.py D:\交付\wind_spgirl_swim

:: 3) 只看缺什么，不写文件
python tools\check_character_delivery.py D:\交付\wind_spgirl_swim --dry-run

:: 4) 警告也当错误（正式提交通用）
python tools\check_character_delivery.py D:\交付\wind_spgirl_swim --strict
```

产出文件（放在包旁边，不放进包）：

| 文件 | 用途 |
|---|---|
| `delivery-report.json` | 机器可读，逐槽位结论 + 尺寸 + 哈希，制作方直接吃 |
| `delivery-summary.md` | 人看的对账单（缺什么、哪张尺寸错） |
| `assets.csv` | 逻辑路径 → sha256 → root → 40 位文件名 |
| `ui_sizes.csv` | 全部槽位的实测尺寸，用于和参考包比对 |

退出码：`0` PASS / `1` FAIL / `2` 用法错误。

### 常见 FAIL 与修法（按出现频率）

| FAIL | 原因 | 修法 |
|---|---|---|
| `size mismatch: 132×131` | 缩放时取整 | 用画布精确尺寸，别用"按比例缩放" |
| `color type 3` | 存成了索引色 | 导出时选 RGBA 8-bit |
| `no alpha` | 白底 PNG | 抠图后导出透明 |
| `corner alpha != 0` | 圆角头像四角是白色 | 蒙版四角清零 |
| `mp3 sample rate 48000` | 录音默认 48k | 转 44.1k |
| `mp3 channels 2` | 立体声 | 转单声道 |
| `mp3 vbr/xing` | 编码器 VBR | CBR 96 kbps |
| `sheet size != template` | 打包图放大 | 回退拆帧路线 |
| `pixel budget > 0.6 Mpx` | 帧太大 | 降分辨率或去重 |
| `unexpected file` | `__MACOSX`/`.DS_Store`/中文说明 | 删掉 |
| `effect_policy missing` | 没写 `effect_request.md` | 补三选一 |
| `duplicate logical` | 同名文件在两处 | 只留一处 |

---

## 12. 交付前 checklist（打印出来勾）

- [ ] 目录名 = `target_code`，全小写无空格
- [ ] `delivery.json`、`request.md`、`effect_request.md` 三件齐全
- [ ] 27 项 PNG 齐（缺的项已确认参考包里也没有）
- [ ] 固定尺寸项：132/95/136/1024×512 精确相等
- [ ] 两形态 `_0`/`_1` 成对、同尺寸、同人物
- [ ] 透明项四角 alpha=0；无预乘；无 16-bit；无调色板
- [ ] 像素资源合计 ≤0.6 Mpx，且已交拆帧或同布局 sheet
- [ ] 语音：44.1k / mono / CBR 96k / 无 Xing；`voice_map.csv` 填了台词
- [ ] 特效策略已选（复用/重皮/原创），路径写得能直接拼
- [ ] 没有 `__MACOSX`、`.DS_Store`、psd、中文名、副本
- [ ] `check_character_delivery.py` 退出码 = 0

---

## 附录 A：40 位文件名的算法（给工程师）

```text
logical  = "character/wind_spgirl_swim/ui/square_132_132_0.png"
hex      = sha1(logical + "K6R9T9Hz22OpeIGEWB0ui6c6PYFQnJGy")
member   = "production/" + root + "_upload/" + hex[0:2] + "/" + hex[2:40]
root     = common | medium | android | ios   （按参考包判定，UI 图多为 medium，语音多为 common）
```

校验示例（可直接复核）：`sha1("master/character/character.orderedmap" + 盐)` =
`2d5cb9b28d18f984a51b345a4d7aab03d77bddfc`，与 1.4.105 那批补丁的落地文件一致 —— 算法没错。

## 附录 B：参考实现位置（制作方）

| 用途 | 文件 |
|---|---|
| 37 项门禁定义与固定尺寸 | `tools/fantasy-gauntlet-mod-tools/wf_character_requirements.py:70-113` |
| UI 派生（从母版裁 24 张） | `tools/fantasy-gauntlet-mod-tools/wf_ui_derive.py` |
| UI 编译（atlas/ATF） | `tools/fantasy-gauntlet-mod-tools/wf_character_ui_compile.py` |
| iOS 资源闭环校验 | `tools/fantasy-gauntlet-mod-tools/wf_ios_resource_audit.py` |
| 语音补丁构建先例 | `tools/build_nephteim_voice_patch.cjs` |
| 一个完整交付报告样本 | `assets/asset-patch/audit/author-content-1043-1.4.117/integration-report.json` |
| 立绘三表契约 | `docs/development/MOD-CHARACTER-PRODUCTION-GATES-20261006.md` |
