# 附录1 · 逆向报告（苹果 1101.ipa vs iOS-1.8.4）

> 存档：一次性的逆向/交付记录，不是操作手册。上级：[iOS 客户端更新](../专题/客户端更新-iOS.md) ｜ 索引：[README](../README.md)

### 16.3 附录1 · 逆向报告（苹果1101.ipa vs iOS-1.8.4）

> 原文：`docs/server-ops/客户端更新包/附录1_逆向报告.md`

生成时间：2026-11-21 · 工作目录  · 分析产物在 
分析对象：
- 旧：`iOS-1.8.4 (1).ipa`（139 MB），CFBundleIdentifier **com.leiting.wf**，CFBundleVersion 1.8.4
- 新：`苹果1101.ipa`（185 MB），CFBundleIdentifier **com.kulo.wf**，CFBundleVersion **1.8.46**（CFBundleShortVersionString 仍是 1.8.4）

---

#### 0. 一句话结论

这不是"新版本"，而是**把原版 1.8.4 客户端改造成私服客户端**（项目内部代号 **StarPoint**，段名/键名前缀 `cn.`、`cn.startpoint`）：

1. **只改了壳和会话层**：游戏本体协议 `pinball.remote.*`（788 个 token）**一个没改**，只多了 1 个 `pinball.remote.util.CompressUtil`。
2. **雷霆 SDK 的 124 条 https URL 被原地改写成** `http://<补零>@124.222.203.221:80/<原路径>`，长度一字不差（纯二进制字符串替换）。
3. **新增 15 个 Mach-O 段（约 180 MB）**，承载 native hook 跳板、改后函数、以及**原版 ABC 数据的逐字节副本**；原来的 `__TEXT` 里只打了 516 处小补丁（主要是把 `__builtin_trap` 桩改成 nop）。
4. **ABC（AVM2 字节码）被重新编译**：新增 41 个 `cn.*` 类（账号/准入/存档/自制内容）、约 200 个 `wfx*` 战斗扩展、约 150 个 `authorHookNNNNN` 方法级 hook、186 条中文 UI 文案。
5. 外部 SWF 只改了 **20 字节**：一个 DoABC 小 tag 里的 16 字节载荷摘要 + 4 字节参数，即"内嵌游戏载荷指纹"。

> 对外部观察者：这就是"同一份 1.8.4，换成私服的登录/存档/运营通道"。

---

#### 1. 包级差异（bundle）

| 项 | 旧 (1.8.4) | 新 (苹果1101) |
|---|---|---|
| zip 条目数 | 3568 | 3568 |
| 顶层文件列表 | 完全相同 | 完全相同 |
| CFBundleIdentifier | com.leiting.wf | **com.kulo.wf** |
| CFBundleVersion | 1.8.4 | **1.8.46** |
| CFBundleShortVersionString | 1.8.4 | 1.8.4（未改） |
| MinimumOSVersion | 12.0 | 12.0 |
| URL scheme | worldflipperlt | worldflipperlt |
| NSAllowsArbitraryLoads | true | true |
| 其它 plist 键 | 含 `From DumpDecrypter`、CTAirSdkVersion、CTMaxSWFMajorVersion（Adobe AIR 标记） | 键集合完全相同 |

体积变化：

| 文件 | 旧 | 新 | 说明 |
|---|---|---|---|
| worldflipper（主二进制） | 108,757,200 | **280,558,224** | +171.8 MB，全部是新增段 |
| worldflipper_ios_release.swf | 10.72 MB (FWS) | 9.56 MB (**CWS** 压缩) | 解压后同为 11,242,024 B |
| asset/ | 76.56 MB | 76.57 MB | 基本不变 |
| LTBundle.bundle | 7.92 MB | 7.92 MB | 不变 |
| Assets.car | 1.63 MB | 1.63 MB | 不变 |

##### 签名：新包根本没重签（沿用旧包的签名块）

- 两个 app 目录都**没有** `_CodeSignature/`、`embedded.mobileprovision`、`SC_Info/`（都是 dump/解包产物，不是 App Store 包）。
- `LC_CODE_SIGNATURE` 指向的签名 blob **两版逐字节相同**：size 2,711,920、SHA256 `8ded5f886d722346e02cd65668f9b1b0…`，superblob 子项也完全一致（CodeDirectory ×2、Entitlements、DER entitlements、Requirements、BlobWrapper）。**这意味着签名对新二进制已失效——签名里的 code slot 校验的还是旧的代码布局。**
- 因此新包必须**重签后**才能安装（Sideloadly/Azule/TrollStore 等）；也说明改造者只改了正文，没动签名。
- 内嵌 entitlements（两版相同）：
  ```xml
  aps-environment                    = production
  com.apple.developer.associated-domains = applinks:game.leiting.com
  application-identifier             = RUH384Q4E8.com.leiting.wf
  ```
  注意 application-identifier 仍写着 **com.leiting.wf**（原开发者 Team ID RUH384Q4E8），与新版 CFBundleIdentifier `com.kulo.wf` 不一致——重签后这些会被覆盖，实际推送能力取决于重签描述文件。

配置文件两版**完全一致**（说明没有偷改渠道/密钥）：
`leiting_Config.plist` = {ORIENTATION 1, CHANNEL_NO 210009, LEITING_GAME wf}；
`AppOmotenashi.plist` = {APP_ID 107, APP_SALT "", DEV_OMOTASHI_SDK_SERVER_URL https://api-common01.cygames.jp/api/v1/}。

---

#### 2. 二进制形态

两版主二进制都是 **thin arm64**（MH_MAGIC_64 / cputype 0x0100000c / filetype 2），**未加密**（LC_ENCRYPTION_INFO_64 cryptid=0，cryptoff 16384、cryptsize 102,776,832 两版**完全相同**——新包不是重签名再解密的产物，只是把旧包的段布局改掉了）。

- `__TEXT` 段大小与 12 个节的偏移/大小**两版完全一致**（`__text` 92,087,940 @16384、`__cstring` 285,229 @92,629,728、`__const` 9,065,725 @93,232,672、`__unwind_info` 421,008 @102,369,040）。唯一变化是 `__eh_frame` 被挪到偏移 9,896。
- `__DATA` filesize 相同（2,801,664），vmsize 2,801,664 → 3,260,416。
- `__LINKEDIT` 3,162,320 → 7,551,632 @273,006,592。
- ncmds 67 → **82**；LC_CODE_SIGNATURE 大小 2,711,920 两版**完全相同**（旧 off 106,045,280 → 新 off 277,846,304）。
- 链接库列表 **46 个完全相同**（CoreFoundation/libc++/libSystem/libz/libobjc/CoreText/QuartzCore/CoreImage/CoreVideo/OpenGLES/Foundation/CFNetwork/CoreGraphics/WebKit/SystemConfiguration/AVFoundation/AdSupport/WatchConnectivity/Social/JavaScriptCore/EventKit/GLKit/SafariServices/CoreLocation/GameController/PhotosUI/MediaPlayer/CoreMotion/Photos/MobileCoreServices/AssetsLibrary/CoreTelephony/CoreMedia/EventKitUI/AudioToolbox/MessageUI/libicucore/libresolv/libxml2/libc++abi/libsqlite3/ImageIO/Contacts/CoreData/GameKit）——没有新增任何系统框架。

运行形态：**Adobe AIR 全静态链接的 captive runtime + AS3(AVM2)/Starling 应用**（plist 的 CTAirSdkVersion、二进制里的 `froid`/`com.distriqt.extension.*`、`Object!http://adobe.com/AS3/2006/builtin` ABC 常量、`adobe.com` 常量池标记都指向 AIR；包内无 Frameworks 目录，因为 AIR 已静态链进主二进制）。**游戏代码是内嵌在 `__const` 里的整份 ABC 字节码（约 5.5–6 MB）**，bundle 里的两个 .swf 只是加载壳（见第 6 节）。

---

#### 3. 原 `__TEXT` 里到底改了什么：516 处

`__TEXT` 逐 4 字节比对（0..102,793,216）：**1,534,354 个 32-bit 字不同，聚成 581 簇**，按节分布：

| 节 | 变化字节 | 性质 |
|---|---|---|
| `__const` | 1,424,120（≈5.56 MB，三大簇 0x059b5b58 长 3,049,688 / 0x05cfe3a8 长 2,283,704 / 0x061a08fc 长 423,676） | ABC 重新编译后的常量池/字节码 |
| `__unwind_info` | 105,100（整节 410 KB 重写） | 因为函数变了，异常表整体重生成 |
| `__TEXT` 头 | 2,460 | Mach-O 头/ncmds 增长 |
| `__text` | **1,560（6.1 KB）** | 真正的代码补丁，见下 |
| `__cstring` | 872（3.4 KB） | URL 改写 |
| `__eh_frame` | 242 | 同 unwind_info |

`__text` 里这 6.1 KB 补丁只有三类模式：

**(a) 把 `__builtin_trap` 桩改成 nop（约 500 处）**
旧代码是固定模式 `mov x8,#0 / mov w9,#0xbeef / movk w9,#0xdead,lsl#16 / str w9,[x8]`（0xb9000109：往 NULL 写 0xdeadbeef，必崩），新代码把最后那条 `str` 换成 `nop`（0xd503201f）——**即被官方埋的致命断言桩被逐个拆掉**。样本地址：0x10000b00c、0x10008e6f0、0x100256b30、0x1004932d4、0x1004ac098、0x1004ac578、0x1004d089c、0x1004def4c、0x100520960。

**(b) 整函数打桩**
0x100312230 旧为真函数体（`stp x28,x27 / stp x20,x19 / stp x29,x30 / add x29,sp,#0x20`），新为 `mov x0,#0; ret; nop; nop` → 该函数被彻底关掉（返回 0）。

**(c) prologue hook**
0x1001122f0 旧（函数入口）`stp x22,x21,[sp,#-0x30]!` → 新 `b 0x107b9e6c0`（跳进新增段 `__CNCACHE` 的包装器，执行完再回到原函数体 +4）。

此外 `__text` 里有 **457 条 B/BL 的目标落在 `__TEXT` 之外**（不是新增段里的数据，而是跳过去执行）：

| 目标段 | 条数 |
|---|---|
| `__LENS`（跳板表） | 403 |
| `__CNRECIO` | 25 |
| `__CNUPDATE` | 13 |
| `__CNSHOP` | 5 |
| `__CNADMIT` | 5 |
| `__CNCACHE` | 3 |
| `__HUDSTATE` | 1 |
| `__CNRECORD` | 1 |
| `__ABYAUTO` | 1 |

完整列表（调用点 VA / 目标 VA / 目标段 / 跳板解析结果）：`native_hooks.csv`（457 行）。

---

#### 4. 新增的 15 个段（约 180 MB）

全部位于 `__DATA` 之后、`__LINKEDIT` 之前，各自只有 1 个 section：

| 段 | vmaddr | vmsize | fileoff | filesize | 可打印串 |
|---|---|---|---|---|---|
| `__LENS` | 0x106524000 | 0x8bc000 | 0x64b4000 | 9,158,656 | 64,955 |
| `__ABYAUTO` | 0x106de0000 | 0x570000 | 0x6d70000 | 5,701,632 | 64,559 |
| `__CNUPDATE` | 0x107350000 | 0x594000 | 0x72e0000 | 5,849,088 | 64,924 |
| `__CNACCT` | 0x1078e4000 | 0x2b4000 | 0x7874000 | 2,834,432 | **0** |
| `__HUDSTATE` | 0x107b98000 | 0x4000 | 0x7b28000 | 16,384 | 3 |
| `__CNCACHE` | 0x107b9c000 | 0x57c000 | 0x7b2c000 | 5,750,784 | 64,836 |
| `__CNCTAB` | 0x108118000 | 0x2b4000 | 0x80a8000 | 2,834,432 | **0** |
| `__CNRECORD` | 0x1083cc000 | 0x578000 | 0x835c000 | 5,734,400 | 64,848 |
| `__CNRCTAB` | 0x108944000 | 0x2b4000 | 0x88d4000 | 2,834,432 | **0** |
| `__CNSHOP` | 0x108bf8000 | 0x578000 | 0x8b88000 | 5,734,400 | 64,857 |
| `__CNSHTAB` | 0x109170000 | 0x2b4000 | 0x9100000 | 2,834,432 | **0** |
| `__CNADMIT` | 0x109424000 | 0x58c000 | 0x93b4000 | 5,816,320 | 64,968 |
| `__CNADTAB` | 0x1099b0000 | 0x570000 | 0x9940000 | 5,701,632 | 38 |
| `__CNRECIO` | 0x109f20000 | 0x3668000 | 0x9eb0000 | **57,049,088** | 586,269 |
| `__EQFIX` | 0x10d9d8000 | 0x2f44000 | 0xd518000 | **49,561,600** | 460,899 |

##### 4.1 每个段里装的是"原版 ABC 的逐字节副本 + 记录表 + 新代码"

实测（对 9 个内容段各取前 ~5.5 MB，按 1 KB 块在老二进制里定位后逐字节比对）：

> **对齐后 0 字节差异。** 每个段开头都塞了一份**老二进制 [0x059ad6d0, ≈0x05f40000) 区间（约 5.5–5.9 MB，即 ABC 常量池+字节码区）的原样拷贝**。

- `__LENS`：副本 5.56 MB，尾部 0x34d400 字节是**记录表**（16 进制形如 `f1 94 06 05 | 08 01 02 00 | 00`，4 字节是 `__TEXT` 内的 VA（如 0x050694f1 → VA 0x1050694f1），后跟类型/标志字节，相邻条目 VA 递增——**一张"被改过的代码位置表"**）。
- `__CNRECORD`：副本 5.59 MB + 2 KB 表。
- `__CNRECIO`（57 MB）：副本重复约 **4 份**（对齐到 22.8 MB）+ 其余为表/新代码。
- `__EQFIX`（49.5 MB）：**几乎全是新代码**（section flag 0x80000400 = 代码；开头就是 `stp x26,x25,[sp,#-0x50]!` 的 ARM64 函数体）。
- `__CNACCT/__CNCTAB/__CNRCTAB/__CNSHTAB`（各 2.83 MB，**零可打印串**）：纯 8 字节指针表（如 0x1044823b8、0x104482418…，全部指向 `__TEXT`）。
- `__CNADMIT/__CNCACHE/__CNUPDATE/__ABYAUTO/__CNSHOP`：新代码 + 副本 + 表混合；每段都恰好含 **1 处** `adobe.com/AS3/2006/builtin`（因为它复制了同一段 ABC 常量池）。

**跳板机制**（`__LENS` 尾部）：
```
adrp x16, #page ; add x16, x16, #off ; br x16     ; 8 字节一跳，后接 nop 对齐
```
例：`__text` 0x1010216c0 的 B → `__LENS` 0x106dde520 → `br` → `__CNRECIO` 0x10b6de870（改后的函数实现）。
所以调用链是：**原版调用点 → `__LENS` 跳板 → 注入段里的改后函数**，改后的实现只在新增段里，原版 `__TEXT` 保持干净。

##### 4.2 唯一能直接读懂的 native 补丁：启动期网络缓存清理

`__CNCACHE` 里的包装器 0x107b9e6c0：
```
stp x29,x30,[sp,#-0x60]! ; 保存 x0-x7 ; mov x29,sp ; bl 0x107b9e700
恢复 x0-x7 ; ldp x29,x30 ; b 0x1001122f4      ; 回到原函数 +4（标准 prologue hook）
```
0x107b9e700 起是新原生函数，引用 0x107ba0700 的字符串表：

```
NSString / NSUserDefaults / NSMutableDictionary
cn.startpoint.startup-network-cache.install-v1      ← NSUserDefaults 键
93843279-d87f-4499-bcc4-2b0fd03a3e05                 ← 安装标识（UUID）
build / NSBundle / NSFileManager
NSFileCreationDate / NSFileModificationDate / NSFileSystemFileNumber / NSFileSize
NSURLCache / removeAllCachedResponses
```

把它按 ObjC 语义还原出来（0x107b9e700 完整反汇编 328 条指令，全部是 NSClassFromString + objc_msgSend）：

```objc
void cn_startpoint_startup_network_cache(void) {
    NSUserDefaults *ud  = [NSUserDefaults standardUserDefaults];
    NSMutableDictionary *snap = [NSMutableDictionary new];
    NSString *key = @"cn.startpoint.startup-network-cache.install-v1";
    snap[@"build"] = @"93843279-d87f-4499-bcc4-2b0fd03a3e05";      // 构建标识
    NSString *path = [[NSBundle mainBundle] bundlePath];
    snap[@"path"]  = path;
    NSDictionary *a = [[NSFileManager defaultManager]
                        attributesOfItemAtPath:path error:NULL];
    snap[@"NSFileCreationDate"]     = a[NSFileCreationDate];
    snap[@"NSFileModificationDate"] = a[NSFileModificationDate];
    snap[@"NSFileSystemFileNumber"] = a[NSFileSystemFileNumber];   // inode
    snap[@"NSFileSize"]             = a[NSFileSize];
    NSDictionary *prev = [ud objectForKey:key];
    if (![prev isEqualToDictionary:snap]) {          // 包体被动过 / 首次安装
        [[NSURLCache sharedURLCache] removeAllCachedResponses];
        [ud setObject:snap forKey:key];
        [ud synchronize];
    }
}
```

→ 启动时**给 .app 目录做一次"安装指纹"（bundle 路径 + 建档时间 + 修改时间 + inode + 大小 + 构建标识 UUID），一旦指纹变化就清空 NSURLCache** —— 防旧缓存、防中间人缓存投毒、防"改包后复用旧缓存"。这是整套改造里唯一被原生代码承载的逻辑，其余全在 ABC 层。命名空间 `cn.startpoint` 与 ABC 里的 `STARPOINT_PLAYER_LOGIN`、`starpoint_player_login_v1`、`sp_session`、`X-SP-SESSION`、`col.ios-184-admission-20260915` 属同一套私服框架（StarPoint）。

---

#### 5. URL 劫持：124 条，长度一字不差

`__cstring` 共 12,957 条，其中 **124 条被替换，长度不匹配 0 条**（原始比对见 `url_hijack_table.txt`，124 行两列）。

替换模板：

```
https://<leiting 域名><路径>  →  http://<N 个 '0' 当 userinfo>@124.222.203.221:80<路径>
```

用 `http://00000@host` 这种"userinfo 填零"写法，是为了**在保持原字符串字节长度不变的前提下**把域名换成 IP+端口——典型的原地 patch 手法（长度不变就不用改任何指针/常量表）。

唯一例外：`https://pv.sohu.com/cityjson?ie=utf-8` → `http://@127.0.0.1:1/cityjson?ie=utf-8`（该请求被主动废掉）。

被接管的域名族：`login*` / `pay*` 共 40+（login.leiting.com、ltpay、loginfog/loginaobi…、payaobi/paycave/paydoll…）、member、ltvipapi、sdklog、logmonitor、adsapi、skyeye/ossskyeye、static、webproxy、hkwebproxyo、ltcapi、captcha、cfgsdk、helper、warning、leitsdkshushu、myip.roguelike.com。

私服侧暴露的 38 个路径前缀（即私服要实现/转发的接口面）：

```
/  /sdk/  /login/  /pay/  /myip  /myip?project=gameCode  /sync_data  /captcha/
/api/  /api/sdklog/report  /api/iplog/report  /api/device/report  /api/event_log/push
/api/skan/query_detail  /api/heartbeat!report.action
/api/sdk_log!addActivateLog.action  /api/sdk_log!addRegisterLog.action  /api/sdk_log!addScreenLog.action
/api/auth_login/check_qualify  /api/micro/login/enter_info  /api/micro/micro_red/enter_position
/area/config.json  /asa/adservices/api  /account_destroy  /account_retrieve/id_card.do
/crm/vip/is_vip  /game_docking_new/savelog  /ip/getIpContry.do?ip=  /user/bind_cid
/SDKCaptcha/AliCaptcha.html  /protocols/leiting/sensitive/part/%@-text_version.txt
/protocols/leiting/sensitive/part/%@_version.txt  /protocols/leiting/third/%@/annex.html
/cityjson?ie=utf-8
```

统计：`124.222.203.221` 在 `__TEXT` 内出现 137 次、在新增段内 353 次（新增段里的副本被"洗"过，域名变成 `xxx.xxx.xxx`/`xxxxxxxxx` 占位）。

---

#### 6. 外部 SWF：只改了 20 字节

- 旧 `worldflipper_ios_release.swf`：**FWS**，11,242,032 B，header fileLength=11,242,032。
- 新：**CWS**（zlib），10,023,964 B，但 header 里 fileLength **仍写 11,242,032**；解压后 body = 11,242,024 B，**与旧等长**。
- 解压后逐字节 diff：**只有 20 字节不同**，全部在 offset `0x00ab87b4`：
  - 16 字节摘要 `a6396dfd3fee07083d4e139caac52167` → `ab2d16786e56fca65f8ab8c9db530715`
  - 4 字节 `38cdcce2` → `ce96c3b1`
  - 该处属于 tag 82 `DoABC`（@11241378，长度 38，名字 `boot_2a1b`）
- 两版 SWF 结构完全相同：body 11,242,024 B、**348 个 tag**、直方图逐项一致：DoABC **284** 个、DefineBinaryData 5、SymbolClass 1、Metadata 21、DefineFont3 1（独占 10.6 MB，承载字体/资源）、DefineBitsJPEG2 7。整个 SWF body 里 `pinball.` 只出现 7 次。
- **284 个 DoABC 全是桩**：每个 `abc_len` 恒为 24 = 4 字节 0 + 20 字节哈希，没有一行可执行 ABC。FFDec 26.5.0 对两版主 SWF 导出 **0 个 .as**（内嵌 BackgroundWorker.swf 同样导出正常，16 个 .as，证明工具链没问题）。
- 两版 BuildInfo 完全相同：`versionNumber "1.8.4"`、`buildTime "2025/06/16_10:23:03"`、`build_uuid "552E5442-F111-4187-9EEF-684F80096088D174"`；内嵌 BackgroundWorker.swf 两版 md5 相同（4ba0b99d…）。

→ 结论：**bundle 里的 .swf 是加载壳**，"boot_2a1b" 里那段 20 字节就是**内嵌游戏载荷的指纹/校验值**（改了载荷就要同步改这 20 字节，否则壳拒绝加载）。真正的 6,900+ 个 `pinball.*` 类在二进制 `__const` 的 ABC 里。

（曾误判二进制 92,661,834 处有内嵌 SWF——其实是 `__cstring` 里的普通字符串 `"FWS"/"CWS"/"ZWS"`，SWF 解析器常量。二进制里没有内嵌 SWF。）

---

#### 7. 新增了什么功能：`cn.*` 扩展层

字符串层面：旧 109,704 → 新 110,891（**+1318 / -131**）。pinball.* 唯一名 6,911 → 6,982，**只新增 4 个**：
`pinball.context.remote.RequestState`、`pinball.dialog.richTextDialog.RichTextAssetKind`、`pinball.remote.util.CompressUtil`、`pinball.ui.component.button.behavior.ButtonAnimationBehaviorKind`
→ **主框架完全沿用 1.8.4，改动集中在 `cn.*` 扩展层 + `wfx*` 战斗扩展。**

##### 7.1 新增 41 个 `cn.*` 类

```
cn.account:PlayerLogin                  cn.admission:AdmissionSession        cn.admission:ClientAdmission
cn.asset:EmptyUpdate                    cn.boss:BossMechanicsRuntime          cn.carry:StageCarryState
cn.content:ContentOperationsState       cn.loading:BattlePackSlicer           cn.loading:GcGate
cn.mod:AuthorState                      cn.mod:CacheCleanupState              cn.mod:GenericDamage
cn.mod:InahoAbilityVisuals              cn.mod:IndependentRushParty          cn.profile:PlayerHistoryState
cn.rules:QuestElementResistance         cn.shop:ShopFirstOpen                 cn.startpoint.startup
cn.storage:LocalRecordIO                cn.town:TownThemeState
cn.ui:AbyssDetails  cn.ui:AbyssRecordDetails  cn.ui:ItemSourceFolderGate  cn.ui:RoundedButton
```

##### 7.2 账号 / 准入 / 存档（原版没有的一整套）

- **挑战-应答准入**：`haxe.crypto.Sha1`、`haxe.crypto.Sha256`、`/client-admission/challenge`、`/client-admission/prove0`、`nonce`、`/player-auth/resume`、`/player-auth/logout`、协议标签 `SP-ADMISSION-1`、会话头 `sp_session / x-sp-session / X-SP-SESSION`、`col.ios-184-admission-20260915`。
- **HMAC 签名（每构建一套 64-hex 密钥，已取到 4 组）**：

  | 构建标签 | 64-hex 密钥 |
  |---|---|
  | `admission-20260915` | `9e5a0427f643227aaccb8a3f96b1e55dc845c5c069bd753f47a477eac225bd55` |
  | `abyss-ex-20260917` | `5d40c46a67eec8ca021625edab4bee34dc2886618a82deec468748a7a59f828e` |
  | `r1031-final-public-20261031` | `9a81ee4f5ed6fbcfbba35a94804d5489ecbcf65131b17c98e264d9a841813ad93` |
  | `author-1043-20260924` | `eaac0f062349f6162b6f60973c6cc807e6c88628ef0f58f8b5fb7d05df961693` |

  签名相关常量：`hmac / keyHex / sha / bytes`、`haxe.crypto.Sha256/Sha1`、校验正则 `^[a-f0-9]{64}$`；协议串 `ios-184-admission-20260915`（= ios-184 + admission-20260915）、标签 `SP-ADMISSION-1`。
- **请求字段**：`sp_admission`、`client_admission`、`sp_session`、`previous_token`、`challenge`、`nonce`、`protocol`、`platform`、`listener`、`req`、`job`、`allowRetry`、`tries`；时间字段 `expires_in_ms / server_time / renew_after_ms / retry_after_ms`；错误码 `CLIENT_RETRY_LATER`、`FALLBACK`，重试正则 `^CLIENT_|^RATE_LIMITED$`。
- **登录流程状态机**：`PlayerLogin`、`AdmissionSession`、`ClientAdmission`、`player_login_trial_v1`、`starpoint_player_login_v1`、`STARPOINT_PLAYER_LOGIN`、`authenticated / force / clearGrant / issued / renew / renew_after_ms6 / SESSION_INVALID6 / CLIENT_RETRY_LATER / FALLBACKK / SERVER_ERROR`。
- **存档/引继**：`inherit_password`（引继密码）、`binding / rebind`、`legacy_migration`、`savedAccounts / persistAccounts / loadAccounts`、`LocalRecordIO`、`PlayerHistoryState`、`StageCarryState`；中文文案含"输入服主提供的一次性绑定码""使用原 UID 和引继密码""防止存档丢失""云端存档仍会保留"。

##### 7.3 战斗系统扩展（约 200 个 `wfx*` 标识符）

- 冲刺 v2：`wfxDashV2Landing / wfxParseDashTags / wfxParseDashV2Tags / wfxDashReplacement`（冷却、回拉距离、弹射速度、蓄力帧数、锁定距离、惯性、可冲刺高度）
- 队伍/队长：`wfxExtraLeaders / wfxAddExtraLeaders / wfxPartyMask / wfxPartyRead`、`wfxAdaptiveElement / wfxAdaptiveSlots`
- 伤害：`wfResolveDamageType + DamageTypeConversion`（变更伤害类型）、`wfxHpLossLedger / WfxCumulativeHpLoss / wfxAccumulateHpLoss`（"全队累计损失的HP达到全队最大HP总和的X%"触发）、`wfxOverflow* / wfxOverlimitFull`
- 能量/技能：`wfxFeverSpecV2 / wfxFeverCatalogV2 / GaugeGainRestriction / wfBlocksGauge / wfAllowsGauge`
- 抗性：`wfxAbilityResistance + QuestElementResistance`（"属性封锁 火水雷风光暗=X%"）
- 其它：`wfxHealAny*`（任意目标治疗）、`wfxSummonFlip*`、`wfxPf4*`（power flip 4 系）
- 首领：`BossMechanics / BossMechanicsRuntime / bossMechanicsTypeRegistered`、`phase1~phase4` 系列（`phase4_weakpoint_kind / phase4_required_rounds / phase4_damage_window_frames / …`，多阶段首领战）、`orochi_ex_v1 / orochi_ex_legacy`（八岐大蛇自定义 EX）
- 自制内容：`kyle_moon`、`white_tiger_summer`、`inaho_midautumn`、`cnmod_inaho_midautumn`

##### 7.4 方法级 hook 框架

`authorHookNNNNN`（如 authorHook13739…93850）、`authorMethodNNNNNN`（authorMethod101329–101340）、`authorEquipmentHookNNNNN`（19453/20867/42623…）、`formalHook_NNNNN`（formalHook_55548）、`m101666_wfIsCursedSoul…m101820_wfxOverlimitFull` ——合计约 150 个，**按方法号对 AS3 方法打补丁**的注册表，配合 `__LENS` 的 457 条 native 跳板。

##### 7.5 运营 / 内容热更

`ContentOperationsState`、`CACHE_CONTENT_RELOAD`、`CONTENT_CLIENT_RELOAD_MESSAGE`（"活动与卡池配置已更新"）、`client_asset_version`、`catalog_digest`、`globalVersions`、`TownThemeState / town_presentation / theme_id`、`ReleaseState20261031`、`AcceptanceRepairsState20261031`、`cn_abyss_details`、玩家资料卡（"世界弹射物语 #我的资料卡"）。

##### 7.6 新增中文文案 186 条

完整清单：`cn_strings.txt`（UTF-8）。覆盖登录/注册/找回/重置（"输入服主提供的重置码""联系服主核验存档""请到群聊下载新版安装包"）、绑定（"输入服主提供的一次性绑定码"）、富文本帮助（"属性封锁""敌人与血量""诅咒与关卡效果""额外领域""本期全服最快""排行报酬"）、战斗参数名（冲刺参数/属性伤害/FEVER槽/限制技能槽增加）、错误提示（暂时无法连接服务器/连接请求较多/当前客户端版本已停止支持）。

---

#### 8. 对"私服重写"（本项目另一个 fuwuqi）的直接含义

1. **协议没变**：客户端仍按 1.8.4 的原版 `pinball.remote.*` 协议发请求，只是 base URL 变成 `http://124.222.203.221:80/`。所以服务端按原版 WDF API 实现即可对上（788 个 remote token，差异仅 `CompressUtil` 1 个）。
2. **多了一层私有鉴权**：`POST /client-admission/challenge → /client-admission/prove(0) → /client-admission/handshake`（HMAC-SHA256 挑战应答，key 为 64-hex 构建密钥，头 `X-SP-ADMISSION`/`X-SP-SESSION`），随后才是 `/player-auth/`（登录，URL 尾部带 64-hex 密钥）、`/player-auth/resume`、`/player-auth/logout`；游戏主 RPC 仍是 **`POST /api/index.php`**。同时保留原版 `/login`、`/sdk/`、`/pay/` 等雷霆 SDK 路径（Struts2 `.action` 后缀端点，如 `/api/heartbeat!report.action`）。
3. **socket 前必须过准入**：状态机字段（`challenge→prove→grant→sp_session`）在 `cn.admission.ClientAdmission/AdmissionSession` 里，摸不到准入就拿不到会话头。
4. **版本校验点**：`client_asset_version`、`catalog_digest`、`globalVersions` + 原生 `cn.startpoint.startup-network-cache.install-v1`；错误串里有"当前客户端版本已停止支持"。
5. **载荷指纹**：SWF 里 284 个 DoABC 桩各带 20 字节模块指纹，其中 `boot_2a1b` 的 20 字节会随载荷变化（旧 a6396dfd… / 新 ab2d1678…），是壳与载荷之间的配对校验；**桩哈希算法未证实**（对 194 个候选 ABC 段试 raw/去 0x00/去 0xFF 均 0 命中，不要当成 sha1(ABC)）。
6. **客户端会调用的接口全表**：从新二进制 ABC 里提取 `pinball.remote.<组>.<方法>` 共 **163 组 / 532 个条目**，已导成 `api_index.csv`（group,method,count,sample_types）。调用量最大的组：common 11、multiBattleQuest 10、profile 8、quest 8、lounge 7、follow 6、shop 6、character 5、boxGacha 5、payment 5、gacha 5、mail 4、party 4、tool 4、news 4、history 4、specialExchange 4、twitter 4、takeOver(Register) 4。**这份表就是服务端要实现的路由面**。
7. **可复用点**：`cn.storage:LocalRecordIO`、`cn.carry:StageCarryState` 这套"客户端本地记录 → 云存档同步"的字段设计，可以直接作为我们服务端存档 schema 的参照。

---

#### 9. 未决 / 建议下一步

- 三个被原生打桩的函数（return 0 的那个 0x100312230、以及被 prologue hook 的 0x1001122f0）具体是什么功能——可从 `__unwind_info` 的栈帧条目 + 邻近字符串确定（技术上可行，未做）。
- `__CN*TAB`（4 × 2.83 MB 指针表）与记录表的精确结构（初步判定为"被改代码位置表"，字段语义未完全解出）。
- 20 字节载荷指纹的算法（是否 = 载荷 SHA1 前 16 字节 + 长度；未验证）。
- 新包签名细节（LC_CODE_SIGNATURE 大小与旧完全相同，code directory 内容未比对）。
- ABC 级 diff：游戏 ABC 在二进制 `__const` 里（不在 SWF 里），需先按 AVM2 格式切分再逐方法比对；Haxe 序列化类型表在 `__const` ~94,077,513 起**明文且两版相同**，可直接读出请求/响应字段与类型（`resolveMap<N>` 序号决定线上字段顺序，复刻 schema 时必须按序）。
- admission 的 body 编码（JSON vs 表单）未验证，建议抓包确认。
- `__CN*TAB` 段（4 × 2.83 MB）的解密/解压未做（B 组测得熵 4.04，本组测得 1.6–2.2，结论待统一）。

---

#### 附录：本次产出的分析文件

| 文件 | 内容 |
|---|---|
| `url_hijack_table.txt` | 124 条 URL 改写对照（旧串 → 新串） |
| `native_hooks.csv` | 457 条 `__text` → 注入段的 B/BL，含跳板解析 |
| `strings_diff.txt` | 增删字符串分类（URL/域名/类名/文案） |
| `cn_strings.txt` | 186 条新增中文文案 |
| `cn_tokens.txt` | 41 个 `cn.*` token |
| `injected_strings.txt` | 15 个新增段的全部字符串（36,056 行，带 VA） |
| `remote_api_diff.txt` | `pinball.remote.*` 协议 token 差异 |
| `diff_raw.json` | 段/节 diff 原始数据 |
| `B_swf.md` | B 组报告：SWF/tag 级逆向 + 私服协议复刻清单（33 KB） |
| `tools\remote_inputs.txt` | 20 个 RemoteInput + 43 个 Response 字段清单 |
| `swf\bgworker_src\` | 内嵌 BackgroundWorker.swf 反编译出的 16 个 .as（资源下载/解压层） |


---
