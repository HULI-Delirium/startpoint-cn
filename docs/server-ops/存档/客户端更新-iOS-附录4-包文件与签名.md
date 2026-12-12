# 附录4 · 包文件与签名

> 存档：一次性的逆向/交付记录，不是操作手册。上级：[iOS 客户端更新](../专题/客户端更新-iOS.md) ｜ 索引：[README](../README.md)

### 16.6 附录4 · 包文件与签名

> 原文：`docs/server-ops/客户端更新包/附录4_包文件与签名.md`

> 对比对象
> - 旧：`\old\Payload\worldflipper.app`（com.leiting.wf，CFBundleVersion 1.8.4）
> - 新：`\new\Payload\worldflipper.app`（com.kulo.wf，CFBundleVersion 1.8.46，CFBundleShortVersionString 仍 1.8.4）
> - 只读分析；主二进制仅做签名解析与字符串交叉引用，不展开反编译。

---

#### 0. 结论速览（TL;DR）

1. **两包结构几乎完全一致**：各 3568 个文件，**新增 0、删除 0、内容变化 9 个**（zip 条目数、目录树、文件个数全同）。变化只落在 3 个配置/描述文件 + 5 个 asset + 主二进制 + SWF 容器。
2. **新包没有有效签名，也没有重签**：`LC_CODE_SIGNATURE` 的整块 blob 与旧包**逐字节相同**（sha256 `8ded5f886d722346e02cd65668f9b1b061a09f6181071c3eb914959f0e6f6334`，2,711,920 字节），CodeDirectory 里 identifier 仍是 `com.leiting.wf`、TeamIdentifier 仍是 `RUH384Q4E8`、`codeLimit` 仍是旧二进制的 106,045,280（新文件 280,558,224）→ 签名覆盖不到新增的 171.8 MB，纯属"占位残留"。
3. **旧包的签名本身也已失效**：抽样 74 个 code slot（首 64 页 + 末 2 页 + 中部 8 页）**全部不匹配**，Info.plist 实测 sha1 也不等于签名槽 1 的哈希 → 旧包同样是"脱壳后被改过"的包（其 Info.plist 带 `From DumpDecrypter` 标记）。
4. 两包**都没有** `_CodeSignature/`、`CodeResources`、`embedded.mobileprovision`、`iTunesMetadata.plist`、`SC_Info/`（3568 个条目中命中 0）→ 无法通过 Apple 的安装校验，只能在越狱/TrollStore 类环境下装。
5. 签名 blob 里的 CMS 证书链是**苹果 App Store 分发证书**（Apple iPhone OS Application Signing → Apple iPhone Certification Authority → Apple Root CA），即**原厂 App Store 签名被原样搬运**，不是企业签、不是自签、不是新签。
6. 资源层出现明确的私服改动：新主二进制里 `124.222.203.221` 出现 **490 次**（旧包 **0 次**），且是**等长字符串替换**（同偏移对照：`https://skyeye.leiting.com/` → `http://@124.222.203.221:80/`，同为 27 字节），leiting 侧 `logmonitor/sdklog/adsapi/member` 等 host 在新包中全部归零。
7. `Assets.car`、`LTBundle.bundle/`（572 文件）、`SobotKit.bundle/`（482 文件）、`icon/`、`zh_Hans.lproj`、`zh_Hant.lproj`、`Settings.bundle/` **逐字节相同**；`asset/` 仅 5 个文件变化（+9,286 字节）。
8. 无任何残留测试/调试文件：两树均无 `.DS_Store`、`.git`、`.svn`、`__MACOSX`、`._*`、`*.log/.bak`、frida/cycript 痕迹。唯一的"dump 标记"是 Info.plist 的 `From DumpDecrypter`（两版都有）。

---

#### 1. 文件级 diff（zip CRC + 解包 sha256/md5）

- zip 条目数：旧 3568 / 新 3568，解包后文件数：3568 / 3568；**only_old = 0，only_new = 0**，内容相同 3559，内容变化 **9**。
- 体积：旧 **213,178,348 B** → 新 **383,763,343 B**，净增 **+170,584,995 B**。

| 目录 | 文件数 旧/新 | 大小 旧 | 大小 新 | 增减 | 变化文件数 |
|---|---:|---:|---:|---:|---:|
| （根目录文件） | 36 / 36 | 123,060,911 | 293,636,626 | +170,575,715 | 3 |
| asset/ | 2426 / 2426 | 80,275,456 | 80,284,742 | +9,286 | 5 |
| LTBundle.bundle/ | 572 / 572 | 8,309,244 | 8,309,244 | 0 | 0 |
| SobotKit.bundle/ | 482 / 482 | 1,291,213 | 1,291,213 | 0 | 0 |
| icon/ | 10 / 10 | 171,102 | 171,102 | 0 | 0 |
| META-INF/ | 38 / 38 | 62,217 | 62,211 | −6 | 1 |
| zh_Hans.lproj/ | 1 / 1 | 3,816 | 3,816 | 0 | 0 |
| zh_Hant.lproj/ | 1 / 1 | 3,804 | 3,804 | 0 | 0 |
| Settings.bundle/ | 2 / 2 | 585 | 585 | 0 | 0 |

##### 1.1 变化文件清单（9 个，md5 对照）

| 文件 | 旧 size | 新 size | 旧 md5 | 新 md5 |
|---|---:|---:|---|---|
| `Info.plist` | 11,560 | 4,319 | e38f042aee8b107284b53b8582d158e5 | 402551a4711a654475fd13f6f9b7b5ef |
| `META-INF/AIR/application.xml` | 4,693 | 4,687 | 7702c594533bdd239cb26e2aa5ddbf6c | df1c3ad1da38479e18a01585867febab |
| `asset/production/ios_bundle/23/a83b55daad153a95f8d5b66667b32e47f3dca2` | 5,485 | 5,932 | e196fce67e5b9124521484fdb7263195 | 91ec2374fae20d648c4d2bf3de7b4550 |
| `asset/production/ios_bundle/96/b97133a2b5c5bc58a4f234d531960136f0729f` | 46,248 | 54,926 | fcba8e57ec8baaa5f29ddfffc02d9da0 | 48cc659d12294d365dfeb09f9d859c79 |
| `asset/production/ios_bundle/c7/b8f9c6f9d572bb625885e0d0c9226c01d9a385` | 64 | 69 | 3b94941583e929e623fe59dfb8d760d7 | 1aab938fe00df2e83e32cdf8a4c2fbbc |
| `asset/production/ios_bundle/ce/d720392bdd8eeb25b339c2e3943f327fea27ba` | 691 | 833 | e205586617796c6b126d9fd0bbc55ee8 | 55955bfd40c5e87451dfff1487f48e9e |
| `asset/production/ios_bundle/dc/bcccb129122c0189c8eab004ecc4516a077f3e` | 466 | 480 | d9fb71db5b55aebb87297adf4ec831e7 | d08758f9be0530672c9a2c5cda4fe967 |
| `worldflipper` | 108,757,200 | 280,558,224 | cdeeaf8397c15142fc06a0721c6c4e86 | a0abaf0d8c5f1f775553260197eef06c |
| `worldflipper_ios_release.swf` | 11,242,032 | 10,023,964 | 269f603d3cc76c18b023a4c92446bc57 | 7f016c2664cac51f3c5b288956c33919 |

二进制 `worldflipper`：文件名/target 里的 "worldflipper" 计数 旧 11 次 → 新 217 次（新增段里大量重复引用）。

##### 1.2 5 个 asset 的具体形态

- `96/...`：PNG（RGBA8），旧 27×1487、新 27×2015；内容是一列等距立方体/方块贴图（iso 风格，紫/蓝/绿/红/黄/金/带星/彩虹等材质），**新版尾部多出约 9–10 个更高稀有度变体**。这是整套 atlas 中的一列，属于"新增内容资源"而非替换。
- `23/...`：4 字节小端长度前缀 + zlib（AIR 资源封装）。解压后是 3 条 atlas 子图索引（offset 1822/3635/5447 → 2266/4079/5891），**随 96 的 PNG 变高而同步更新** → 两者是同一图集的"图 + 索引"。
- `c7/...`：同格式，解压 22 字节，旧新解压结果**完全相同**，仅 zlib 重新压缩（64→69 B）→ 说明这些 asset 被某个打包工具**重新压缩/重写**过，不是原样拷贝。
- `ce/...`、`dc/...`：无压缩不透明二进制（entropy 7.48–7.72，首字节 0x9d；旧新前 3 字节相同：`9d d6 41…`/`9d d8 ef…`、`9d 95 cb 4a…`/`9d 95 cb 4e…`），非 AES 全块加密。**内容类型未证实**（zlib/raw-deflate/PIL 均解不开）。

> 注意：`asset/production/ios_bundle/**` 下 227 个 PNG 全都使用**被改写的小写魔数** `89 50 6e 67`（\x89 p n g），不是标准 `\x89PNG`；两版一致，属该资源包固有封装，不是本次改动。

---

#### 2. Info.plist 键级完整 diff

- 顶层键 **68 个**（两版相同），扁平化 **167 个**（两版相同），**键集合无任何增删**。
- 格式变化：旧 = XML plist（11,560 B）→ 新 = 二进制 plist（`bplist00`，4,319 B）。**尺寸下降 7,241 B 纯属格式转换**，不是内容删减。

##### 2.1 值变化的键（仅 3 个）

| 键 | 旧 | 新 |
|---|---|---|
| `CFBundleIdentifier` | com.leiting.wf | **com.kulo.wf** |
| `CFBundleURLTypes[0].CFBundleURLName` | com.leiting.wf | **com.kulo.wf** |
| `CFBundleVersion` | 1.8.4 | **1.8.46** |

（`CFBundleURLSchemes` 仍是 `worldflipperlt`，未改。）

##### 2.2 未变化的语义要点（两版一致，可作"原厂血统"证据）

`CFBundleShortVersionString=1.8.4`、`CFBundleDisplayName/CFBundleName=世界弹射物语`、`CFBundleExecutable=worldflipper`、
`CTAirSdkVersion=51.2.1.5`、`CTMaxSWFMajorVersion=51`、`CTNamespaceURI=http://ns.adobe.com/air/application/51.2`、`CTInitialWindowContent=worldflipper_ios_release.swf`、`CTPushNotificationEnabled=True`、
`renderMode=direct`、`DebugMode=False`、`TestMode=False`、`EnablePingback=False`、
`DTXcode=1620`、`DTXcodeBuild=16C5032a`、`DTAppStoreToolsBuild=16F3`、`DTPlatformVersion=18.2`、`DTSDKName=iphoneos18.2`、`DTPlatformBuild=22C146`、
`MinimumOSVersion=12.0`、`UIRequiredDeviceCapabilities=[arm64, opengles-2]`、`UIDeviceFamily=[1,2]`、`UIRequiresFullScreen=True`、
`NSAllowsArbitraryLoads=True`、`NSAdvertisingAttributionReportEndpoint=https://logmonitor.leiting.com`、`LSApplicationQueriesScheme=ltcapp`、`ITSAppUsesNonExemptEncryption=False`、`UIUserInterfaceStyle=Light`。

**两版都带 `/From DumpDecrypter = True`** —— 新包的 plist 是从旧包改出来的（不是从 App Store 原件重做），这是包血统最直接的证据。

Extensions 列表（10 个，两版完全相同）：`com.digitalstrawberry.ane.share`、`com.distriqt.Core`、`crackify`、`com.distriqt.Battery`、`com.digitalstrawberry.ane.storeReview`、`com.distriqt.Application`、`generateSignature`、`com.gibits.leitingaar`、`pinball.vibration`（外加 AIR 自带项）。

---

#### 3. 签名与权限

##### 3.1 新包是否签名 —— 否（有 blob，但无效、非新签）

| 项 | 结果 |
|---|---|
| `LC_CODE_SIGNATURE` 位置/大小 | 旧 @106,045,280 / 2,711,920；新 @277,846,304 / 2,711,920 |
| **blob 内容** | **两版逐字节相同**，sha256 `8ded5f886d722346e02cd65668f9b1b061a09f6181071c3eb914959f0e6f6334` |
| `_CodeSignature/CodeResources` | 两包都没有 |
| `embedded.mobileprovision` | 两包都没有 |
| `iTunesMetadata.plist` / `SC_Info/` | 两包都没有 |
| CD `codeLimit` | 106,045,280（= 旧二进制代码区；新文件 280,558,224） |
| CD `identifier` / `teamID` | `com.leiting.wf` / `RUH384Q4E8`（未随 bundle id 改） |
| 抽样校验 code slot | **74/74 全部不匹配**（对旧包自身） |

结论：新包沿用旧包的签名 blob，**不是重新签名**；而且旧包的 blob 在旧包上就已经对不上（脱壳/改包所致）。也就是说两包都是"签名失效"状态，签名只起"看起来有签名"的占位作用。

##### 3.2 超级 blob 结构（两版相同）

```
SuperBlob(0xfade0cc0) len=2,698,312 count=6
  0xfade0c02 CodeDirectory             1,035,862 B   ← 主 CD（SHA-1）
  0xfade0c01 Requirements                   96 B
  0xfade7171 Entitlements (XML plist)      426 B
  0xfade7172 DER entitlements              170 B
  0xfade0c02 CodeDirectory (第二份)      1,657,306 B   ← 备用 CD
  0xfade0b01 CMS 签名                      4,392 B
```

CodeDirectory 主表字段：`version=0x20500`、`flags=0x0`（无 adhoc）、`hashType=1(SHA-1)`、`hashSize=20`、`pageSize=12(4096B)`、`hashOffset=518062`、`identOffset=96`、`nSpecialSlots=7`、`nCodeSlots=25890`、`codeLimit=106,045,280`、`execSegLimit=0x6208000`、`execSegFlags=0x1`、`runtime=0`。

特殊槽哈希：slot1 Info.plist `a212a8fd…`、slot2 Requirements `f45cb5b1…`、slot3 ResourceDir `d97840bc…`、slot4 Application 全 0、slot5 Entitlements `737561e2…`、slot6 DER 全 0、slot7 Signature `a98886c4…`。
Info.plist 实测 sha1：旧 `e4e43d8cc5efb9e2c45f42a4f535bbbe04bca259`、新 `e822b4334110999f2adb181c78eb56be2fe494c3`，**都不等于 slot1** → 两版 plist 都在签名之后被改过。

##### 3.3 Entitlements（两版完全相同）

**嵌入二进制的（签名 blob 内，`0xfade7171`，426 B）**：
- `aps-environment` = `production`
- `com.apple.developer.associated-domains` = `applinks:game.leiting.com`
- `application-identifier` = `RUH384Q4E8.com.leiting.wf`

**AIR 描述文件里的（`application.xml` 的 `Entitlements` CDATA，两版相同）**：
- `com.apple.developer.associated-domains` = `applinks:game.leiting.com`
- `aps-environment` = `production`
- `beta-reports-active` = `true`

→ 权限层面**零差异**：新包既没有新增任何权限，也没有把 associated-domains 改成私服域名（仍指向 game.leiting.com）。

##### 3.4 签名者判定：苹果 App Store 分发证书（原厂，非企业签/非自签）

CMS 里的证书链（可读字符串实证）：
- 叶证书 Subject：`Apple iPhone OS Application Signing`，Issuer：`Apple iPhone Certification Authority`，有效期 `2025-03-26 17:06:37Z` ~ `2027-04-21 17:02:19Z`
- 中间证书：`Apple iPhone Certification Authority` ← `Apple Root CA`，`2017-05-10` ~ `2030-12-31`
- 根证书：`Apple Root CA`，`2006-04-25` ~ `2035-02-09`
- 附带 plist 属性含 `cdhashes`（两份 CD 的摘要），OCSP/CRL 指向 `ocsp.apple.com`、`crl.apple.com`

→ 这是**苹果官方 App Store 分发签名**，只能来自原厂安装包；新包把它原样拷贝过去，属"签名搬运"。没有任何企业证书、自签名证书痕迹。

---

#### 4. AIR descriptor 与其余配置文件 diff

##### 4.1 `META-INF/AIR/application.xml`（4693 → 4687，−6 B）

**只有 2 行变化**：
- `<id>com.leiting.wf</id>` → `<id>com.kulo.wf</id>`
- iPhone `InfoAdditions` 内 `<key>CFBundleURLName</key><string>com.leiting.wf` → `com.kulo.wf`

**关键旁证：`<versionNumber>1.8.4</versionNumber>` 与 `<versionLabel>1.8.4</versionLabel>` 未随 `CFBundleVersion=1.8.46` 更新** → 改包者只动了 id，忘了/没动 AIR 版本号，属手工改包痕迹。

其余不变：`initialWindow.content=worldflipper_ios_release.swf`、`renderMode=direct`、`depthAndStencil=true`、`supportedLanguages=zh`、10 个 icon 尺寸、`requestedDisplayResolution=high`、`Entitlements` CDATA（见 3.3）。

##### 4.2 AIR 扩展包（两版完全相同）

`META-INF/AIR/` 共 38 个条目。两个**自制 ANE** 值得记录（它们与"私服/防破解"主题直接相关，且两版一致）：
- `crackify` v1.0.0：`libCrackify.a`，`CrackifyInitializer/CrackifyFinalizer`，AS3 类 `crackify/CrackifyExtension`（mod 1568027171032），digest `5d5609d1c0f8081458b2ea1fa2052ebdfd86cd2c673ca7298ab48c33a129141c`，`-ios_version_min 9.0`
- `generateSignature` v1.0.0：`libGenerateSignature.a`，`ExtInitializer/ExtFinalizer`，AS3 类 `generateSignature/GenerateSignatureExtension`（mod 1568027169676），digest `d829cb3188507f0ea149f73596fa232b0f317b6c5ee12f6a10ffc08c7273f82e`，`-ios_version_min 9.0`

其余为第三方：`com.distriqt.Application 4.7.182`、`com.distriqt.Battery`、`com.distriqt.Core`、`com.digitalstrawberry.ane.share 1.0.5`、`com.digitalstrawberry.ane.storeReview 1.1.0`、`com.gibits.leitingaar`、`pinball.vibration`。
`META-INF/AIR/license.txt`（856 B）是一条 `LIC2390860d83203b755ef60316043a5c069c858f21d9485737af473387c75b340856278ca9b36999188756e248de8387f82ddb6f4c9430635454632bde9c1da0900d8582f6de976ccb14ca9a7a5a11f7ec9196c84544ea48b3a75c21c47208f14ec267b35b2a83cd1f9e37d0ae3df2606e901cafc6c6df05ccf30a219b42012829d693ae681815d41aab0ed6043a31c34cb95bf098e1d828e4489d7c68e847f81251a7243abff07c623d3bba5c45a443c831ae8172fa58ea9c87e6eb01c2a82e6b3e2e8eca4a499cb8f09e7004c8e67f8d557c8cc8253de45fa0d9f50c61f0848b4f080e083da690318dee97dc37806bcf78278db6184dcaf755bbba9f1995f39cee64523ad1a11566aa07f4ecb2da530bbc81f930a6f925e3f5080081c97bda60e0d172a8b83c8c8c0e1b02ebae64b5ead422753760e8bef8759fe873d9a343d9e3fa9ed2a1d1ccf52a6eff091f795ddf877514fb0e770cf8b6564249d23fe89fb1bb8e17ad1b3961a83e7e8a0723ccfca951a6dfe471984f5e60227a59f01b34bd2f9e1f5278bd56d007f83a94d034a4914852f7100c6dc1afb44a89c2b22a0f310787f649a131f4fac85` 形式的 license 串（两版相同）。

##### 4.3 其余 plist — 全部逐字节相同

| 文件 | 大小 | 结果 | 内容要点 |
|---|---:|---|---|
| `leiting_Config.plist` | 385 | 相同 | `ORIENTATION=1`、`CHANNEL_NO=210009`、`LEITING_GAME=wf`、`GAME_NAME=世界弹射物语` |
| `AppOmotenashi.plist` | 423 | 相同 | `APP_ID=107`、`APP_SALT`（空）、`APP_OPTIONS=1`、`DEV_OMOTENASHI_SDK_SERVER_URL=https://api-common01.cygames.jp/api/v1/` |
| `PrivacyInfo.xcprivacy` | 8,707 | 相同 | 隐私清单（未改） |
| `Settings.bundle/Root.plist` | 523 | 相同 | 单项 `contact_number`（Title=ContactNumber，默认空） |

→ 私服化**没有**改动这些配置：渠道号仍 210009（雷霆），客服 SDK 仍指向 cygames 官方地址。

---

#### 5. 资源文本扫描（URL / IP / 关键词）

扫描范围：`asset/`、`LTBundle.bundle/`、`SobotKit.bundle/`、`Settings.bundle/`、`zh_Hans.lproj`、`zh_Hant.lproj` 以及全包 3568 个文件的原始字节搜索。包内文本类文件 91 个（xml/txt/json/plist/html/strings 等）。

##### 5.1 资源文本里的 URL host（新包统计）

| 次数 | host |
|---:|---|
| 29 | ns.adobe.com |
| 9 | www.adobe.com |
| 8 | www.apple.com |
| 6 | static.leiting.com |
| 4 | member.leiting.com |
| 2 | logmonitor.leiting.com |
| 2 | ossskyeye.leiting.com |
| 2 | www.leiting.com |
| 1 | api-common01.cygames.jp |

**资源层面没有发现私服域名/IP**：`124.222.203.221` 在全部资源文件（asset/LTBundle/SobotKit/Settings/lproj）中 **0 次**；没有明文 token/secret；`licence/license` 只在 `LTBundle.bundle/Contents/Resources/authLogin.txt` 出现 1 次（正常文案）。

##### 5.2 `kulo` 的命中

全包命中 5 个文件，其中**只有 2 个是真命中**：
- `Info.plist`、`META-INF/AIR/application.xml` → bundle id（真命中）
- `LTBundle.bundle/.../common-text_0.txt` → base64 里的 `…Eukulo0Th…`（误报）
- `SobotKit.bundle/emoji/expression.json`、`expression_en.json` → 表情 `[骷髅]` 的拼音 `kulou`（误报）

##### 5.3 `124.222.203.221` —— 位于主二进制，且是等长替换

- 旧包 `worldflipper`：**0 次**；新包 `worldflipper`：**490 次**（`__TEXT` 137 次，新增的 15 个自定义段内 353 次）。
- 同偏移对照（决定性证据）：

```
offset 0x5881811 附近
OLD: ... @"NoticeBean"  %@green/pic/auditClientAsy  ␀ https://skyeye.leiting.com/ ␀ msg ...
NEW: ... @"NoticeBean"  %@green/pic/auditClientAsy  ␀ http://@124.222.203.221:80/ ␀ msg ...
```

两个字符串都是 **27 字节**（`https://skyeye.leiting.com/` = 27，`http://@124.222.203.221:80/` = 27）→ 改包工具采用**等长字符串就地覆盖**，不是重排。变体 `http://0000000@124.222.203.221:80/`、`http://000000@…` 等是"原串更长时用 0 补齐成 URL userinfo"的产物（`0000000@` 即 `<userinfo>@`）。

- **规模**：旧二进制里可解析出 **154 个不同 URL host**，新二进制只剩 **56 个**（其中 14 个是新增的 `124.222.203.221` 变体与 `127.0.0.1:1`）→ 约 **98 个 leiting 域名被清空**，仅 9 个计数未变（`www`、`acts`、`ltkf`、`pay`、`id`、`safe`、`ltc`、`push`、`game`）。
- 被覆盖掉的 leiting host（按字节串计数，旧 → 新）：`logmonitor.leiting.com` 11 → **0**、`sdklog.leiting.com` 4 → **0**、`adsapi.leiting.com` 3 → **0**、`ossskyeye.leiting.com` 4 → **0**、`member.leiting.com` 2 → **0**、`helper` 2 → **0**、`skyeye` 2 → **0**、`ltcapi` 2 → **0**、`webproxy` 2 → **0**、`static` 2 → **0**、`hkwebproxyo` 2 → **0**、`login.leiting.com` 2 → **0**、`worldflipper.leiting.com` 1 → **0**，另有约 90 个 `login*/pay*/test*` 单次域名全部归零；`pay.leiting.com` 1→1、`game.leiting.com` 1→1 未改。
- 主二进制里 `leiting.com` 总计数：旧 150 → 新 45。

##### 5.4 SWF 资源

`worldflipper_ios_release.swf`：旧 = **FWS**（未压缩，header 后长度 11,242,032），新 = **CWS**（zlib 压缩，header 仍声明 11,242,032）。解压后两者正文长度均为 11,242,024，**仅 20 个字节不同**（偏移 `0xab87b4`–`0xab87c7`，位于文件尾部 `boot_2a1b` 标记之后的 20 字节校验/签名字段）：
- 旧 `a69d6dfd3fee0708 3d4e139caac52167 38cdcce2`
- 新 `ab2d16786e56fca6 5f8ab8c9db530715 ce96c3b1`

→ **SWF 内容没有被改**（URL 数 64 个仍为 64，IP 0 次），只是被"重新保存为压缩格式 + 替换了那 20 字节校验块"。这 20 字节疑似该游戏的资源自校验/签名位，未证实其算法。

---

#### 6. 判断：苹果1101 这个包是怎么做出来的

**一句话：它是"旧 1.8.4 脱壳包"上做的二次改包（repackage），不是重签、不是重新编译。**

证据链：

1. **血统**：新 `Info.plist` 带 `From DumpDecrypter`，`application.xml` 的 `versionNumber/versionLabel` 仍为 1.8.4；`Assets.car`、`LTBundle.bundle`、`SobotKit.bundle`、`icon/`、两个 `.lproj`、`Settings.bundle`、`leiting_Config.plist`、`AppOmotenashi.plist`、`PrivacyInfo.xcprivacy` 与旧包**逐字节相同**。→ 以旧包目录树为底，原地改文件，不做重新构建。
2. **签名**：`LC_CODE_SIGNATURE` blob 与旧包**逐字节相同**（含苹果 App Store 证书链、identifier=com.leiting.wf、codeLimit=旧代码大小）。若是重签，blob 必然变化、identifier 会变成 com.kulo.wf、`_CodeSignature` 与 `embedded.mobileprovision` 会存在。→ **未重签**，且两包的 `_CodeSignature/`、`embedded.mobileprovision`、`CodeResources` 都已被剥离。
3. **必需文件改动清单**（共 9 个）：
   - `Info.plist`：bundle id + CFBundleURLName + CFBundleVersion（并顺带转成二进制 plist）
   - `META-INF/AIR/application.xml`：`<id>` + `<key>CFBundleURLName</key>` 的值
   - `worldflipper`（主二进制）：URL 串等长替换为 `124.222.203.221:80` + 追加 15 个自定义段（约 +171.8 MB 的 AS3/数据，段名 `__LENS/__ABYAUTO/__CNUPDATE/__CNACCT/__HUDSTATE/__CNCACHE/__CNCTAB/__CNRECORD/__CNRCTAB/__CNSHOP/__CNSHTAB/__CNADMIT/__CNADTAB/__CNRECIO/__EQFIX`）
   - `worldflipper_ios_release.swf`：FWS → CWS 重压缩 + 尾部 20 字节校验块替换
   - 5 个 `asset/production/ios_bundle/**`：一组方块贴图 atlas（图 + 索引）扩充，另 2 个不透明数据文件跟着更新
4. **流程推断**：拆 zip → 改 Info.plist/application.xml → 二进制打补丁（字符串等长替换 + 追加段 + 修正 load commands）→ 替换/新增资源 → 重新打 zip（`Payload/worldflipper.app` 结构保留）→ 丢弃 `_CodeSignature`/mobileprovision。整个过程可由成熟的 iOS"改包/私服客户端"工具一次完成（bundle id 改为 `com.kulo.wf`、版本号 1.8.46 也符合私服各自的发布号规则）。
5. **可安装性**：无有效签名 + 无 mobileprovision → 常规 iOS 无法安装；需越狱签名（ldid/自签 + AppSync）或 TrollStore 之类绕过校验的机制。**是否可直接安装未证实**。

---

#### 7. 未证实 / 存疑项

- `asset/.../ce/...`、`dc/...` 两个不透明二进制（entropy ≈7.5–7.7，0x9d 起头）的具体格式与用途 —— 未解出（非 zlib/非 PIL/非 AES 整块）。
- 15 个新增段的封装格式（段内可读到 `flash.utils`、`ByteArray`、`NSUserDefaults`、`cn.startpoint.startup-network-cache.install-v1`、UUID `93843279-d87f-4499-bcc4-2b0fd03a3e05`）—— 判断为 AS3/SWF 数据块，具体容器未证实。
- SWF 尾部那 20 字节校验字段的算法（疑似游戏自身完整性签名，与 `crackify`/`generateSignature` ANE 可能相关）—— 未证实。
- 新包在真机上的可安装性（TrollStore/越狱/自签）—— 未验证。


---
