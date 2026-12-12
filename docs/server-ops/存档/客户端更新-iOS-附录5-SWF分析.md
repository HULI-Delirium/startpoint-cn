# 附录5 · SWF 分析（三层拆解 + 补丁层）

> 存档：一次性的逆向/交付记录，不是操作手册。上级：[iOS 客户端更新](../专题/客户端更新-iOS.md) ｜ 索引：[README](../README.md)

### 16.7 附录5 · SWF 分析（三层拆解 + 补丁层）

> 原文：`docs/server-ops/客户端更新包/附录5_SWF分析.md`

> 范围：`_reold` 与 `_re
ew` 两份 IPA 中的 SWF 与可执行体。
> 结论用词：**已证** = 有可复现的二进制/源码证据；**未证实** = 推断或证据不足。
> 本报告只给路径、偏移、类名、字段，不贴大段源码。导出源码树保留在 `_reswf` 下。

---

#### 0. 结论摘要（先看这里）

1. **两个 SWF 的可执行代码都被剥空了。** 两份 `worldflipper_ios_release.swf` 解压后 body 长度完全相同（11,242,024 B），348 个 tag **逐字节对比只有 20 字节不同**，且这 20 字节落在一个名叫 `boot_2a1b` 的 DoABC 桩里。
2. **284 个 DoABC 全部是"桩"**：`abc_len = 24`，内容 = 4 字节 0 + 20 字节哈希。没有任何可反编译的 AVM2 字节码，所以 FFDec 对主 SWF 导出 **0 个 .as 文件**（两版都是）。SWF 里只剩资源（字体、7 张 JPEG、BuildInfo 字符串、内嵌 BackgroundWorker.swf）和一张"模块哈希清单"。
3. **真正的游戏代码与全部版本差异在可执行体 `worldflipper`（Mach-O arm64）里。** 旧版 108,757,200 B；新版 280,558,224 B，在 `__DATA` 之后**多插了 15 个段**（`__LENS`/`__ABYAUTO`/`__CN*`/`__EQFIX`，共约 167 MB），`__LINKEDIT` 从 105,594,880 被推到 273,006,592。
4. **游戏逻辑两版是同一条版本线。** 从可执行体提取的 AS3 类名集合：`pinball.remote.*` 旧 216 / 新 217，**只多一个 `pinball.remote.util.CompressUtil`**；`pinball.common.*` 旧 830 / 新 830，**完全一致**。也就是说新包不是"新版本游戏"，而是"**同一个游戏 + 私服补丁层**"。
5. **私服补丁层的完整证据链已拿到**（仅存在于新版，旧版出现 0 次）：`124.222.203.221` 出现 490 次；`/api/index.php`、`/player-auth/{,logout,resume}`、`/client-admission/{challenge,prove,handshake}`、请求头 `X-SP-ADMISSION` / `X-SP-SESSION`、字段 `sp_admission`/`client_admission`/`sp_session`/`challenge`/`nonce`、协议串 `ios-184-admission-20260915`、签名算法 **HMAC-SHA256（hmac.keyHex.sha.bytes + haxe.crypto.Sha256 + 正则 `^[a-f0-9]{64}$`）**。
6. **每个私服构建带一套独立凭据**：`/player-auth/` 后面跟 64 位 hex 密钥 + 构建标签，目前抓到 4 组（见 §5.3）。要复刻服务端，**必须按构建标签分别配密钥**。
7. `kulo` 在两份可执行体与两份 SWF 中**出现 0 次**（未证实与本案有关）。`api/index.php` 旧版仅 1 次（相对路径常量），新版 41 次。
8. 官方 CN 服域名仍是 `worldflipper.leiting.com`（旧版字符串；新版用 `^https?://[^/]+` 正则把 origin 抠出来改写到 `124.222.203.221`）。

---

#### 1. 环境与工具（可复现）

| 项 | 值 |
|---|---|
| 旧 SWF | `_reoldPayloadworldflipper.appworldflipper_ios_release.swf` 11,242,032 B，`46 57 53` = **FWS**（未压缩） |
| 新 SWF | `_re
ewPayloadworldflipper.appworldflipper_ios_release.swf` 10,023,964 B，`43 57 53` = **CWS**（zlib） |
| 两版 header | version = 0x2C (44)；fileLength = 0x008AAB30 = 11,242,032（**两版相同**，CWS 的 fileLength 指解压后长度） |
| 解压后 body | 两版均 11,242,024 B；frame_rate=60.0；frame_count=1；**tag 数均 348** |
| 可执行体 | `_re{old,new}Payloadworldflipper.appworldflipper` |
| 反编译器 | FFDec (JPEXS) **26.5.0**，`_re	oolsfdecfdec.jar`，跑在 OpenJDK 25 上**正常**（无 java25 兼容问题，故无需退化到自写 ABC 解析） |
| 自写解析器 | `_re	oolsswf_parse.py`（FWS/CWS/ZWS + RECT + tag 遍历 + ABC 常量池/trait） |

关键环境坑（记录以免重踩）：**用 heredoc 把 Python 喂给 win_bash 会吞掉字面 NUL 字节**，导致 `b"\x00"` 变成 `b""`，曾产生"284 个 ABC 全部解析失败"的假结论。所有分析脚本必须用 write 工具落成 `.py` 再执行；控制台需 `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` 否则 GBK 控制台会在中途抛 UnicodeEncodeError。

---

#### 2. 第一层：SWF 自写解析与 tag 对比

##### 2.1 tag 直方图（两版**完全一致**）

| code | 名称 | 个数 | 数据长度合计 |
|---|---|---|---|
| 0 | End | 1 | 0 |
| 1 | ShowFrame | 1 | 0 |
| 9 | SetBackgroundColor | 1 | 3 |
| 21 | DefineBitsJPEG2 | 7 | 266,516 |
| 65 | ScriptLimits | 21 | 84 |
| 69 | FileAttributes | 1 | 4 |
| 73 | DefineFontAlignZones | 1 | 303,753 |
| 75 | DefineFont3 | 1 | **10,625,285**（偏移 10,031） |
| 76 | SymbolClass | 1 | 598 |
| 77 | Metadata | 21 | 7,845 |
| 82 | **DoABC** | **284** | **17,571** |
| 86 | DefineSceneAndFrameLabelData | 1 | 10 |
| 87 | **DefineBinaryData** | 5 | 19,052 |
| 88 | DefineFontName | 1 | 31 |
| 93 | Tag93(未知) | 1 | 2 |

解析正好走到 EOF（End 在 11,242,022，body 长 11,242,024），说明 tag 表是真的，不是解析漂移。

**tag 结构层面"新增/删除"：两版都没有。** 没有新增 tag、没有删除 tag、没有大小变化。所有差异都在 tag 内部（且只有一处）。

##### 2.2 决定性证据：唯一的 20 字节差异

对两个解压后 body 做全量字节 diff：**只有一段连续差异，共 20 字节，位置 body offset 11,241,396**。其余全部逐字节相同。

该位置落在 tag #344（DoABC，tag 起点 11,241,376，datalen=38，短格式头，payload 起点 11,241,378），tag 名 `boot_2a1b`：

```
old payload: 01000000 626f6f745f32613162 00 00000000 a6396dfd3fee07083d4e139caac5216738cdcce2
new payload: 01000000 626f6f745f32613162 00 00000000 ab2d16786e56fca65f8ab8c9db530715ce96c3b1
```

- `01000000` = flags（lazy init）
- `626f6f745f32613162` = "boot_2a1b"
- 之后 `00`（空 name）+`00000000`，再 20 字节
- 20 字节 = SHA-1 尺寸的**模块指纹**，两版不同

**这就是"游戏代码版本差异"的全部二进制表现**：不是代码变了，而是 `boot_2a1b` 这个模块的指纹变了（因为它引用了私服补丁层，补丁层不同 → 指纹不同）。两版 `_BuildInfo_*` 也完全相同（见 §2.5），确认正式版号没动。

##### 2.3 284 个 DoABC 全是桩（stub）

每个 DoABC 的 `abc_len` **恒等于 24**（4 字节 0 + 20 字节哈希），例如：

- tag #3 `com/bit101/components/Component` → `00000000 60bc808fe7a631049a3323c118435c694ae3ad68`
- tag #153 `font/SYCN` → `00000000 60bc808f...`
- tag #344 `boot_2a1b` → `00000000 a6396dfd...` / `ab2d1678...`

正常 ABC 应以 `minor(2) major(2)` 开头（本作是 `1000 2e00` = minor 16 / major 46），这里全是 `0000 0000`。**SWF 里没有一行可执行字节码。**

尽管如此，**模块清单还在**，它本身就是一份"这个 App 由哪些库组成"的证据（完整 284 条见 `_re	oolsdoabc_names.txt`；用 FFDec 的 tag 列表也能看到）：`com/bit101/*`（minimalcomps UI）、`starling/*`（Starling GPU 2D 框架）、`com/hurlant/crypto/*`（AESKey、DESKey、TripleDESKey、SHA1、SHA256、HMAC、PKCS5、ARC4）、`org/iotashan/oauth/*`（OAuthSignatureMethod_HMAC_SHA1、OAuthRequest、OAuthConsumer、OAuthToken）、`mx/utils/UIDUtil`、`com/adobe/utils/AGALMiniAssembler`、`font/SYCN`、`_res/_BuildInfo_*`、`boot_2a1b`。

> 这解释了为什么游戏资源（76MB asset）在 `asset/` 而代码不在 SWF：**代码是"外挂"进可执行体的**（见 §4）。

##### 2.4 SymbolClass（tag #345，14 个符号）

| id | 符号 |
|---|---|
| 0 | `boot_2a1b` |
| 1/2/3 | `_res._BuildInfo_build_uuid` / `_BuildInfo_buildTime` / `_BuildInfo_versionNumber` |
| 4/5 | `pinball.asset.view.GeneralWindowBaseBitmapData` / `PositiveButtonBitmapData` |
| 6/7/8 | `pinball.scene.companyLogo._CompanyLogoView.CitailLogo` / `CygamesLogo` / `DummySplash` |
| 9/10 | `pinball.scene.splash._SplashView.UpperSplash` / `LowerSplash` |
| 12 | `battstat_bat$eda6...`（DefineBinaryData，Windows .bat） |
| 14 | `BackgroundWorker_swf$b9b2...`（内嵌 SWF） |
| 16 | `font.SYCN` |

##### 2.5 DefineBinaryData（5 个）与 BuildInfo

**布局坑**：payload = CharacterID(UI16) + Reserved(UI32) + Data，**数据从 payload+6 开始**（不是 +4，也不是 +2；按 +4 读会得到 `S\x116` 这种假 SWF 头）。

| char_id | 内容 |
|---|---|
| 1 | `_res._BuildInfo_versionNumber` = **"1.8.4"** |
| 2 | `_res._BuildInfo_buildTime` = **"2025/06/16_10:23:03"** |
| 3 | `_res._BuildInfo_build_uuid` = **"552E5442-F111-4187-9EEF-684F80096088D174"** |
| 14 | **内嵌 SWF**（`43 57 53` = CWS v17，声明 30,774 B，实际 16,456 B）= BackgroundWorker |
| 12 | Windows 启动脚本（`@ECHO OFF :: Check for Windows NT 4 or later...`） |

三份 BuildInfo 两版**完全一致** → 正式版本号、构建时间、UUID 都没有变。**这是"两个包是同一份游戏"最直接的自我证据。**

##### 2.6 Metadata（21 个）

全部是 Adobe ASC 标准戳：`<asc:compiler name="ActionScript Compiler" version="2.0.0" build="354209"/>`，变体 build 值有 `1234`、`354207`、`354193`、`0`。无自定义元数据，两版相同。

##### 2.7 字体不是夹带

`DefineFont3` fontID=16，fontFlags=0x8c，nameLen=0（空名），numGlyphs=**21,251**，payload 熵 7.14 —— 真实 CJK 字形轮廓（10.6 MB），不是藏起来的压缩包。**已排除"代码藏在字体里"的可能。**

##### 2.8 SWF 层结论

`worldflipper_ios_release.swf` 是一个**壳**：资源 + 模块哈希清单 + 版本信息。两版差异 = 1 个模块指纹（20 B）。**任务 1 要求的"游戏代码版本差异"在 SWF 层不存在** —— 差异全部在可执行体（§4）与它携带的补丁层（§5）。

---

#### 3. 第二层：FFDec 导出结果

命令行（顺序敏感，错误顺序只会打印帮助）：
```
java -Xmx3g -jar tools/ffdec/ffdec.jar -onerror ignore -export script <outdir> <swf>
```

| 目标 | 输出目录 | 结果 |
|---|---|---|
| 旧主 SWF | `_reswfold_src` | **0 个 .as**（导出耗时 ~20s，无内容） |
| 新主 SWF | `_reswf
ew_src` | **0 个 .as**（同上） |
| 内嵌 BackgroundWorker.swf | `_reswfgworker_srcscripts` | **16 个 .as** ✅ |

因为主 SWF 全是桩，**FFDec 路线无法产出 pinball.* 源码**，这不是工具问题（同一份 ffdec 解内嵌 SWF 完全正常）。任务 3 的"两类 .as 树 diff 按 sha1"因此退化为"两份空树"——但**等价信息用可执行体里的类名集合 + 哈希清单补上了**（§4.4）。

内嵌 SWF 导出的 16 个类（AIR 资源下载/更新层，与"游戏怎么拉资源"直接相关）：
- `BackgroundWorker.as`
- `com.coltware.airxzip.*`：ZipCRC32、ZipEndRecord、ZipEntry、ZipError、ZipErrorEvent、ZipEvent、ZipFileReaderBytes、ZipHeader、zip_internal、crypt.ICrypto、crypt.ZipCrypto
- `com.gbits.update.*`：**AssetDownloader**、ExtratInfo、**ResourcePreloader**、**ZipExtrator**

> 复刻服务端时，资源分发走的就是这套：HTTP 拉 zip → 本地解压 → ResourcePreloader 装载。资源清单格式可从这 4 个类还原（未展开，属 F 组资源线）。

---

#### 4. 第三层：可执行体（真正的代码所在）

##### 4.1 Mach-O 头

两版：`magic=0xfeedfacf`、`cputype=0x0100000C`(arm64)、`filetype=2`(MH_EXECUTE)、`flags=0x200085`。
load commands：旧 **67** / 新 **82**（+15，正好对应新增段）；`sizeofcmds` 7,584 → 9,864。

##### 4.2 段布局对比

旧（108,757,200 B）：
- `__TEXT` file=0 size=0x6208000（102,793,216），12 个 sect：`__text` 16,384..92,104,324（92,087,940 B）、`__objc_stubs` 92,126,720(+123,968)、`__gcc_except_tab` 92,250,688(+351,000)、`__cstring` 92,629,728(+285,229)、`__objc_methname` 92,914,957(+317,705)、`__const` 93,232,672(+9,065,725)、`__ustring` 102,298,398(+70,640)、`__unwind_info` 102,369,040(+421,008)
- `__DATA` file=102,793,216 size=0x2ac000（22 sect，含 `__const` 102,803,216+1,621,416、`__objc_selrefs`、`__cfstring`、`__objc_const`）
- `__LINKEDIT` file=105,594,880 size=0x3040d0 → 文件尾 108,757,200；`CODE_SIGNATURE` 106,045,280 +2,711,920

新（280,558,224 B）：
- `__TEXT`/`__DATA` 布局**不变**，只两处小改：`__unwind_info` 421,008 → 422,036；`__DATA` vm size 0x2b8000 → 0x31c000（文件大小不变）
- 在 `__DATA` 之后**插入 15 个新段**（文件偏移正好从旧 `__LINKEDIT` 的 105,594,880 开始），把 `__LINKEDIT` 推到 273,006,592

| 段 | file offset | size | 节名 |
|---|---|---|---|
| `__LENS` | 105,594,880 | 9,157,744 | __payload |
| `__ABYAUTO` | 114,753,536 | 5,700,320 | __payload |
| `__CNUPDATE` | 120,455,168 | 5,849,041 | __payload |
| `__CNACCT` | 126,304,256 | 2,833,104 | __payload |
| `__HUDSTATE` | 129,138,688 | 16,384 | __payload |
| `__CNCACHE` | 129,155,072 | 5,735,236 | __payload |
| `__CNCTAB` | 134,905,856 | 2,833,360 | __payload |
| `__CNRECORD` | 137,740,288 | 5,729,099 | __payload |
| `__CNRCTAB` | 143,474,688 | 2,833,776 | __payload |
| `__CNSHOP` | 146,309,120 | 5,732,527 | __payload |
| `__CNSHTAB` | 152,043,520 | 2,834,000 | __payload |
| `__CNADMIT` | 154,877,952 | 5,807,816 | __payload |
| `__CNADTAB` | 160,694,272 | 5,696,240 | __payload |
| `__CNRECIO` | 166,395,904 | 57,046,304 | __payload |
| `__EQFIX` | 223,444,992 | 49,546,212 | **__text** |

合计新增约 167 MB。命名规律：`__CN**` = **CN**（中国服/中文）补丁数据；`*TAB`/`__CNACCT` 是同名段的"表"版本（加密或压缩，熵 4.04，见 4.3）。

##### 4.3 段内容统计（可证）

对每段统计三个标记：`pinball.remote` 字符串、`124.222.203.221`、ABC 头 `10 00 2e 00`：

| 段 | pinball.remote | 124.222.203.221 | ABC 头 |
|---|---|---|---|
| __LENS | 979 | 10 | 1 |
| __ABYAUTO | 979 | 10 | 1 |
| __CNUPDATE | 980 | 11 | 1 |
| __CNACCT | 0 | 0 | 0 |
| __HUDSTATE | 0 | 0 | 0 |
| __CNCACHE | 980 | 11 | 1 |
| __CNCTAB | 0 | 0 | 0 |
| __CNRECORD | 980 | 11 | 1 |
| __CNRCTAB | 0 | 0 | 0 |
| __CNSHOP | 980 | 11 | 1 |
| __CNSHTAB | 0 | 0 | 0 |
| __CNADMIT | 980 | **17** | 1 |
| __CNADTAB | 0 | 0 | 0 |
| __CNRECIO | **8,820** | **153** | 9 |
| __EQFIX | 6,860 | 119 | 7 |

解释（**未证实**）：每个可读的 `__CN*` 段都内嵌了一份"App 的 AS3 类型表 + 补丁字符串"；`*TAB`/`__CNACCT` 是同内容的加密/压缩副本（`__CNACCT` 熵 4.04）。可读段熵约 6.2 = 明文代码+字符串，未压缩。

##### 4.4 AS3 类清单差异（等价于"源码树 diff"）

用"在 RemoteInput/RemoteOutput/Response/Remote 后缀处切分"的分词器（原始字符串是**连写**的，不切分会把 `AgreementRemoteInputVpinball...` 当成一个类名）：

| 命名空间 | 旧 | 新 | 差异 |
|---|---|---|---|
| `pinball.remote.*` | 216 | 217 | **+1：`pinball.remote.util.CompressUtil`** |
| `pinball.common.*` | 830 | 830 | **0** |

- 新类 `pinball.remote.util.CompressUtil` 首次出现在 **offset 123,264,022**（`__CNUPDATE` 段内），旧版 `find() = -1`。
- 其上下文（AS3 字符串表连写，可直接读出用途）：
  `...Android/account.player_login_trial_v1. ^[1-9]\d{0,14}$ .unreadable .haxe.crypto.Sha1 ._device .flash.Lib pinball.remote.util.CompressUtil .closeError .x-sp-session .X-SP-SESSION .sp_session ...`
  → 压缩工具类是**补丁层新增**的，与 session 头、SHA1、设备号正则一起出现在同一张表里。
- 其余 `pinball.remote.*` 常量池（`_re	oolspinball_remote_all.txt`、`pinball_common_all.txt`、`remote_inputs.txt`、`remote_io_classes.txt`）两版**完全一致** → 游戏自身的远程接口**一条都没改**。

**结论：新包不是新版本，是"同一客户端 + 外挂补丁"。** 要复刻服务端，接口集合取任意一版即可；要对接这个私服，则必须实现 §5 的 admission 层。

##### 4.5 Haxe 类型表 = 现成的协议 schema

可执行体 `__const` 里（偏移约 **94,077,513** 起）有完整的 Haxe 序列化类型表，**明文、两版相同**。这是复刻服务端最有价值的一块：它直接给出每个请求/响应类的字段名、类型和嵌套关系。已验证样本：

```
user_daily_challenge_point_list  Q  haxe.ds.Option<Array<pinball.common.data.challengePoint.DailyChallengePointData>>
vmoney                            ;  haxe.ds.Option<pinball.common.data.player.PaidVirtualMoney>
free_mana                         8  haxe.ds.Option<pinball.common.data.player.mana.FreeMana>
player_history_topic_list         }  Map<pinball.master.generated.PlayerHistoryTopicIndex,
                                      pinball.remote.playerHistory.index.PlayerHistoryIndexResponseTopicData>
resolveMap595  =  pinball.remote.playerHistory.index.PlayerHistoryIndexResponse
{ viewer_id : pinball.common.data.player.ViewerId, role : ..., rank : Int,
  owned_degree_count : haxe.ds.Option<Int>, name : String, ... }
pinball.remote.profile.updateSetting.ProfileUpdateProfileSettingsRemoteInput
pinball.remote.payment.start.PaymentStartRemoteInput
pinball.remote.party.publish.PartyPublishRemoteInput
```

**关键机制**：字段名与类型之间那个单字符（`Q`/`;`/`8`/`}`）是 Haxe 的**类型标签字节**，不是分隔符。`resolveMap<N>` 是 haxe.Serializer 的**类注册序号**——所以序列化线上格式里，**响应类的出现顺序就是 resolveMap 的编号顺序**，顺序错了服务端就反序列化不了。复刻时必须按常量池里的顺序导出 `resolveMap` 表（`_re	oolshaxe_types.txt` 为原始抓取，尚需按序整理）。

---

#### 5. 私服补丁层（新包独有）——服务端复刻的核心

全部落在 `__CN*` 段内，旧版**零出现**。核心命名空间：`cn.admission`、`cn.account`、`cn.asset`、`cn.boss`、`cn.carry`、`cn.content`、`cn.loading`、`cn.mod`、`cn.profile`、`cn.release`、`cn.rules`、`cn.shop`、`cn.startpoint.startup`、`cn.storage`、`cn.town`、`cn.ui.AbyssRecordDetails`（共 17 个新包，完整清单 `_re	oolscn_tokens.txt`）。

> 命名很有辨识度：`cn.release`、`cn.rules`、`cn.mod`、`cn.startpoint.startup` —— 这是**私服客户端补丁**的典型命名，不是官方包结构。

##### 5.1 认证/准入协议（两条独立链路）

**(A) 玩家登录：`/player-auth/`**
- `POST http://124.222.203.221/player-auth/` + 64-hex 密钥（每构建不同，见 5.3）
- `/player-auth/resume` —— 会话续期（带 `previous_token`）
- `/player-auth/logout` —— 注销
- 代码侧：`cn.account.PlayerLogin`、`STARPOINT_PLAYER_LOGIN`（登录流程常量）、`accounts`、`expires_at`、`remember`、`attempted`

**(B) 客户端准入：`/client-admission/`**
- `POST /client-admission/challenge` → 服务端下发 `challenge` + `nonce`
- `POST /client-admission/prove` → 客户端回证（HMAC）
- `POST /client-admission/handshake`（`handshake1` 也出现过）
- 另有 `/client-admission/9`（疑似版本化路径）
- 代码侧：`cn.admission.ClientAdmission` / `cn.admission.AdmissionSession`

**AdmissionSession 状态机（从字段名还原，未证实细节）**：`grant`/`clearGrant`/`issued`/`validUntil`/`renewAt`/`retryAt`/`rebind`/`epoch`/`mustBind`/`force`/`waiters`/`running`，错误码 `CLIENT_RETRY_LATER`、`FALLBACK`；时间字段 **`expires_in_ms` / `server_time` / `renew_after_ms` / `retry_after_ms`**（服务端返回，毫秒）。

**ClientAdmission 行为（字段名即流程）**：`observe` → `refreshSession` → `failQueue`/`beforeQueue` → `queueCanceled` → `beforeSocketConnect` → `socketClosed` → `inspect` → `forwardAdmission` → `deliver` → `attempt` → `transport`/`sendAbsolute`/`finishRequest` → `hmac`/`keyHex`/`sha`/`bytes` → `raise`；生命周期 `lifecycle`/`lastTick`/`elapsed`/`queues`/`connects`/`retryAction`。
→ **它在 socket 连接之前做准入，把 token 塞进后续请求**（`forwardAdmission`/`sendAbsolute`）。

##### 5.2 传输格式（已证）

| 项 | 值 | 证据 |
|---|---|---|
| 主 API 路径 | `/api/index.php` | 字面量；正则 `\/api\/index\.php$`；`FilePrivateNS:ClientAdmission$http://124.222.203.221/api/index.php` |
| URL 匹配正则 | `^https?:\/\/[^\/]+` | origin 提取，用于把官方 origin 换掉 |
| 主机重写 | `nextApi` + `BuildConfig.KEY`/`ORIGIN` | `...nextApi.\/api\/index\.php$...` |
| 请求头 | `X-SP-ADMISSION` / `x-sp-admission`，`X-SP-SESSION` / `x-sp-session` | 大小写两套都在表里（AS3 里小写用于取值、大写用于发头） |
| 字段 | `sp_admission`、`client_admission`、`sp_session`、`previous_token`、`challenge`、`nonce`、`protocol`、`platform`、`listener`、`req`、`job`、`allowRetry`、`tries` | `RequestState` 表内连写 |
| 协议版本串 | `ios-184-admission-20260915`（拆开是 `ios-184` + `admission-20260915`） | 下发给 `/client-admission/challenge` 的 `protocol` |
| 标签 | `SP-ADMISSION-1` | 与 player-auth URL 相邻 |
| 重试判定 | 正则 `^CLIENT_|^RATE_LIMITED$` + 字段 `tries` | 401/429 类语义 |
| 设备号校验 | `^[1-9]\d{0,14}$` + `_device` | 旧版也有该正则，新版与 session 头同表 |
| 密钥格式校验 | `^[a-f0-9]{64}$` | 出现 2 次，紧邻 `AbyssRecordDetails`/`update_required` 表 |
| 客户端资源版本 | `client_asset_version` + `^\d+\.\d+\.\d+$` + `update_required` | 私服自己的资源版本校验 |
| 序列化 | **Haxe Serializer**（`resolveMap<N>`、`haxe.ds.Option`）为主；`ObjectEncoding.AMF3`/`objectEncoding` 只用于二进制缓存块（DownloadedCacheForSection） | 见 §4.5 |

**未证实的部分**：body 究竟是 `application/x-www-form-urlencoded` 还是 `application/json`——`application/x-amf` 在旧版只出现在 AIR 运行时 cstring（offset 92,649,784），与业务无关；`application/json` 在 `__CN*` 段内出现过但无法定位到具体请求。**建议用抓包确认**，不要凭字符串猜。

##### 5.3 每构建独立凭据（重要）

`/player-auth/` 后面紧跟 64 位 hex 与构建标签。目前抓到 **4 组**：

| 64-hex 密钥 | 构建标签 | 出现偏移(new) |
|---|---|---|
| `9e5a0427f643227aaccb8a3f96b1e55dc845c5c069bd753f47a477eac225bd55` | `admission-20260915` | 157,644,328（__CNADMIT） |
| `5d40c46a67eec8ca021625edab4bee34dc2886618a82deec468748a7a59f828e` | `abyss-ex-20260917` | 174,817,685（__CNRECIO） |
| `9a81ee4f5ed6fbcfbba35a94804d5489ecbcf65131b17c98e264d9a841813ad93` | `r1031-final-public-20261031` | 207,501,307（__CNRECIO） |
| `eaac0f062349f6162b6f60973c6cc807e6c88628ef0f58f8b5fb7d05df961693` | `author-1043-20260924` | 194,415,280（__CNRECIO） |

另有 `1208388cb8a03153db321e7ecda120a122e9d14db6a01f053db866d84b48af1b2`、`280400177921be7626d37ff46f414c95305ce847f4f3feab99c529873c605bb` 两个近似 64-hex 串（长度 65/63，可能被前后字节污染，**未证实**）。

**判读（未证实但高度一致）**：这些是 HMAC 密钥（`keyHex`），配合 `^[a-f0-9]{64}$` 校验使用；构建标签用于服务端区分客户端构建、配套下发不同密钥/协议版本。4 个标签各带日期（2026-09-15/09-17/09-24/10-31），像是**同一私服的多期客户端**。

同表还出现 `haxe.crypto.Sha256`、`haxe.crypto.Sha1`、`hmac`、`keyHex`、`sha`、`bytes`、`encodeURIComponent` 语义的 `sendAbsolute` —— 签名形态基本确定为 **HMAC**(SHA256 或 SHA1，未证实哪个用于哪层) **+ hex 密钥**。

##### 5.4 SDK 端点也被整体重定向（新发现）

新版里 `124.222.203.221` 不只承接游戏 API，还承接**雷霆 SDK** 的全部端点（旧版一份都没有，说明 SDK 端点表原本不在主二进制，或原本是别的域名）：

```
/api/mg_log!addMgLoginLog.action          /api/mg_log!addMgCreateRoleLog.action
/api/mg_log!addMgRegisterLog.action       /api/sdk_log!addActivateLog.action
/api/sdk_log!addRegisterLog.action        /api/sdk_log!addScreenLog.action
/api/heartbeat!report.action              /api/auth_login/check_qualify
/api/device/report                        /api/event_log/push
/api/iplog/report                         /api/skan/query_detail
/api/micro/login/enter_info               /api/micro/micro_red/enter_position
/ip/getIpContry.do?ip=                    /SDKCaptcha/AliCaptcha.html
/account_destroy                          /account_retrieve/id_card.do
/crm/vip/is_vip                           /game_docking_new/savelog
/shijtswy/version/                        /captcha/
/user/bind_cid                            /sync_data
/wf_crash/crash.php                       /pay/
/protocols/leiting/sensitive/part/%@_version.txt
/protocols/leiting/third/%@/annex.html
```

`.action` 后缀 = **Struts2**，说明这是雷霆 SDK 的 Java 后端。私服把 SDK 后台也一锅端了 → **复刻服务端时，SDK 侧接口必须一起实现，否则登录链路走不通**（未证实：也可能只是 SDK 日志上报失败但游戏仍可进）。

**`@` 前那一串 0 不是笔误**：对照官方原串可确认它是 `http://<uid>@host` 形式的 URL userinfo，补丁把 uid 段写成了 0。所以 `https://login.leiting.com/` → `http://124.222.203.221:80/`、`https://testloginbeta.leiting.com/` → `http://0000000@124.222.203.221:80/`；**`@` 前后属于同一条 URL，不是两条**。

**官方域名 → 私服地址完整映射**（交叉核对 `url_hijack_table.txt`，约 60 条，节选）：

| 官方原址 | 被改写到 |
|---|---|
| `https://login.leiting.com/` | `http://124.222.203.221:80/` |
| `https://member.leiting.com/` | `http://@124.222.203.221:80/` |
| `https://ltpay.leiting.com/` | `http://124.222.203.221:80/` |
| `https://sdklog.leiting.com/` | `http://@124.222.203.221:80/` |
| `https://skyeye.leiting.com/` | `http://@124.222.203.221:80/` |
| `https://ltvipapi.leiting.com/` | `http://00@124.222.203.221:80/` |
| `https://static.leiting.com/SDKCaptcha/AliCaptcha.html` | `http://@124.222.203.221:80/SDKCaptcha/AliCaptcha.html` |
| `https://login.leiting.com/ip/getIpContry.do?ip=` | `http://124.222.203.221:80/ip/getIpContry.do?ip=` |
| `https://testloginbeta.leiting.com/` | `http://0000000@124.222.203.221:80/` |
| `https://testmemberbeta.leiting.com/` | `http://00000000@124.222.203.221:80/` |
| `https://testpaybeta.leiting.com/` | `http://00000@124.222.203.221:80/` |
| `https://testsafebeta.leiting.com/` | `http://000000@124.222.203.221:80/` |
| `https://testpushbeta.leiting.com/user/bind_cid` | `http://000000@124.222.203.221:80/user/bind_cid` |
| `https://testltvipapi.leiting.com/` | `http://000000@124.222.203.221:80/` |
| `["https://loginslave1.roguelike.com","https://loginslave2.leiting.com"]` | `["http://0000000@124.222.203.221:80","http://00000@124.222.203.221:80"]` |
| `["https://payslave1.roguelike.com","https://payslave2.leiting.com"]` | `["http://00000@124.222.203.221:80","http://000@124.222.203.221:80"]` |
| `["https://memberslave1.roguelike.com","https://memberslave2.leiting.com"]` | `["http://00000000@124.222.203.221:80","http://000000@124.222.203.221:80"]` |
| `["https://ltpayslave1.roguelike.com","https://ltpayslave2.leiting.com"]` | `["http://0000000@124.222.203.221:80","http://00000@124.222.203.221:80"]` |
| `https://adsapi.leiting.com/api/event_log/push` | `http://@124.222.203.221:80/api/event_log/push` |
| `https://myip.roguelike.com/myip?project=gameCode` | `http://@124.222.203.221:80/myip?project=gameCode` |
| `https://pv.sohu.com/cityjson?ie=utf-8` | **`http://@127.0.0.1:1/cityjson?ie=utf-8`**（指向 1 端口 = 主动屏蔽） |

> 关键点：
> 1. 劫持范围覆盖 **登录/会员/支付/日志/风控/推送/IP 归属地** 全部 SDK 域名，不止游戏 API。复刻服务端至少要接受这些路径的请求并返回"成功"，否则登录链路大概率卡住（未证实：也可能仅日志失败不阻断）。
> 2. `roguelike.com` 是同一 SDK 的备用从库域名（slave），也一起被换。
> 3. `pv.sohu.com`（第三方 IP 归属地）被指到 `127.0.0.1:1` —— **主动拒绝地理上报**，私服典型手法。

##### 5.5 原官方主机（对照）

- 游戏本体：`worldflipper.leiting.com`（含 `worldflipper.leiting.com-preparation_maintenance_dia` 维护期文案），旧版即存在；新版没有新增官方域名。
- SDK 侧：`login.leiting.com`、`member.leiting.com`、`ltpay.leiting.com`、`sdklog.leiting.com`、`skyeye.leiting.com`、`ltvipapi.leiting.com`、`static.leiting.com`、`adsapi.leiting.com`，以及 `*.roguelike.com` 从库。
- 改写机制：`^https?:\/\/[^\/]+` 正则抠出 origin → 查表替换 → 拼回原 path。因此 **path 保持不变**（`/api/index.php`、`/player-auth/...` 都是原 path 或补丁新增 path）。

---

#### 6. 服务端复刻清单（可直接照此实现）

##### 6.1 必须实现的 HTTP 面

| 方法 | 路径 | 用途 | 关键字段 |
|---|---|---|---|
| POST | `/api/index.php` | 游戏主 RPC（Haxe 序列化 body） | 游戏自定义，见 §4.5 resolveMap |
| POST | `/player-auth/` | 玩家登录（URL 带构建密钥） | accounts、device、token |
| POST | `/player-auth/resume` | 会话续期 | `previous_token` |
| POST | `/player-auth/logout` | 注销 | sp_session |
| POST | `/client-admission/challenge` | 取 challenge/nonce | `protocol=ios-184-admission-20260915`、`platform` |
| POST | `/client-admission/prove` | 提交 HMAC 证明 | `challenge`、`nonce`、proof |
| POST | `/client-admission/handshake` | 建会话/绑定 | — |
| * | `/client-admission/9` | 版本化准入（用途未证实） | — |

##### 6.2 响应必须带的头/字段

- 响应头：`X-SP-ADMISSION`（准入票据）、`X-SP-SESSION`（会话票据）
- 准入响应 JSON/AMF：`expires_in_ms`、`server_time`、`renew_after_ms`、`retry_after_ms`；错误码 `CLIENT_RETRY_LATER`、`CLIENT_*`、`RATE_LIMITED`
- 会话绑定：`grant`、`epoch`、`mustBind`、`rebind`（重绑）、`force`

##### 6.3 服务端校验逻辑（还原自客户端流程）

1. `challenge` 随机下发（含 `nonce`）；
2. 客户端用 hex 密钥做 HMAC（数据含 challenge/nonce/protocol/platform），hex 编码回填；
3. 服务端按构建标签**选对应密钥**验签；
4. 签发 `sp_admission`（短票）与 `sp_session`（长票），并给 `expires_in_ms`/`renew_after_ms` 让客户端定时续；
5. 后续每个游戏请求校验 `X-SP-SESSION`，过期走 `/player-auth/resume`。

##### 6.4 需要从常量池继续挖的量

- 20 个 `RemoteInput` + 43 个 `Response` 类名（`_re	ools
emote_inputs.txt`）→ 每个类的字段在 Haxe 类型表里，需按 `resolveMap` 序号整理成完整 schema（**下一步工作**）
- 主 RPC 的 body 编码（Haxe Serializer 的 `resolveMap` 序号必须与服务端一致）——这是复刻里最容易踩雷的地方

---

#### 7. 未证实 / 存疑清单

1. **stub 哈希的算法**：`boot_2a1b` 那 20 字节是不是 sha1(真实ABC)？对 194 个候选 ABC 区段试了 raw / rstrip(0x00) / rstrip(0xFF) / 两者，**0 命中** 281 个桩哈希。→ **不要声称 sha1(ABC)==桩哈希**。
2. **ABC 边界未知**：`__const` 里有 358 处 `10 00 2e 00`，195 处通过严格校验；但真实模块边界没定位到。
3. **`__LENS`/`__ABYAUTO` 开头就是 `10 00 2e 00`，随后 string_count 解出 33,554,431（不可能）** → 不是可直接用的 ABC，是混淆/包装容器（未证实具体格式）。
4. **4 个 64-hex 常量与构建标签的对应关系**：同表相邻，推断是 per-build HMAC key，但没在运行期验证哪个用于 challenge、哪个用于 prove。
5. **body 编码**：`application/json` 是否真的被用于 admission 请求，未证实（建议抓包）。
6. **`kulo` 全 0**：两份 SWF + 两份可执行体都没有，与本案无关（除非在别处，如 asset/ 或 LTBundle.bundle，其他负责人）。
7. **`http://00000000@124.222.203.221` 形式**：疑似 SDK URL 模板占位，未证实。
8. **`__CNACCT`/`*TAB` 段**：熵 4.04，无明文，未证实是加密的还是压缩的（无密钥无法解）。

---

#### 8. 产物索引（全部在 `_re` 下）

**分析脚本** `_re	ools`：`swf_parse.py`（SWF/ABC 解析器）、`probe1..probeH.py`（各阶段探针）、`scan_bin.py`。

**数据文件** `_re	ools`：
- `doabc_names.txt` —— SWF 里 284 个 DoABC 模块名
- `abc_starts_OLD.txt` / `abc_starts_NEW.txt` —— 可执行体里 195 个合法 ABC 头偏移
- `pinball_remote_all.txt` / `pinball_common_all.txt` / `remote_inputs.txt` / `remote_io_classes.txt` —— 类清单
- `cn_strings.txt` —— 补丁段 1,930 条候选字符串
- `cn_tokens.txt` —— `cn.*` 新命名空间
- `binscan_old.txt` / `binscan_new.txt` —— 关键字命中
- `bindiff_runs.txt` —— 共区段 4,002 段差异明细

**导出源码树** `_reswf`：`old_src`（0 文件）、`new_src`（0 文件）、`bgworker_srcscripts`（16 个 .as）、`nested_bgworker.swf`、`app_abc_new.bin`（从 `__LENS` 切出的 9,157,744 B 可疑容器）。

**工具** `_re	oolsfdec` —— FFDec 26.5.0 完整解压（83 文件），可直接复跑。


---
