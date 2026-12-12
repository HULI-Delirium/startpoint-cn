# 客户端更新：iOS 私服包静态更新（原指导书 §16.1–§16.2）

> 上级：[服务器运营指导书](../StarPoint-CN-服务器运营指导书.md) ｜ 索引：[README](../README.md)
> 四份存档附录：[附录1 逆向报告](../存档/客户端更新-iOS-附录1-逆向报告.md)、[附录2 接口契约](../存档/客户端更新-iOS-附录2-接口契约.md)、[附录3 原生层分析](../存档/客户端更新-iOS-附录3-原生层分析.md)、[附录4 包文件与签名](../存档/客户端更新-iOS-附录4-包文件与签名.md)

### 16.1 基线速查（先看这几个数）

| 项 | 旧版 1.8.4（雷霆官方） | 新版 1101（kulo/私服） |
|---|---|---|
| 主二进制大小 | 108,757,200 | **280,558,224** |
| 主二进制 md5 | `cdeeaf8397c15142fc06a0721c6c4e86` | `a0abaf0d8c5f1f775553260197eef06c` |
| load command 数 | 67 | **82** |
| 段数 | 4 | **19**（新增 15 段） |
| IPA 大小 / md5 | — | 185,734,455 / `89046644179d7ae8b123905e79494af1`（样例包） |

其它必须记住的常量：

- **VA↔文件偏移有三段不同差值**：`__TEXT/__DATA` Δ=`0x100000000`；15 个注入段 Δ=`0x100070000`；`__EQFIX/__LINKEDIT` Δ=`0x1004c0000`。
- **私服 IP `124.222.203.221` 出现 490 次**，其中带 `http://` 前缀的 113 次；`worldflipper.leiting.com` 只剩 24 次（只是维护公告里微博链接的 referer 参数，不是 API base）。
- **签名对新二进制已失效**：codeLimit 106,045,280；identifier `com.leiting.wf`；teamID `RUH384Q4E8`；SHA-1 / 4KB 页 / 25,890 槽 / 6 个 superblob。
- **包内 3568 个条目，旧→新只改了 9 个文件**；`assets` 整体 md5 `406fcc687e7aad3c9c2ff351d3977fa6`（未变）。
- 游戏已关服：官方 iOS **1.8.4 是最后一版**；此后更新只跟 Android 端走（见 16.2 §9）。

15 个注入段（顺序即文件布局）：

| 段 | 起址 | 大小 | 性质 |
|---|---|---|---|
| `__LENS` | 0x106524000 | 9,158,656 | — |
| `__ABYAUTO` | 0x106de0000 | 5,701,632 | — |
| `__CNUPDATE` | 0x107350000 | 5,849,088 | — |
| `__CNACCT` | 0x1078e4000 | 2,834,432 | — |
| `__HUDSTATE` | 0x107b98000 | 16,384 | — |
| `__CNCACHE` | 0x107b9c000 | 5,750,784 | — |
| `__CNCTAB` | 0x108118000 | 2,834,432 | — |
| `__CNRECORD` | 0x1083cc000 | 5,734,400 | — |
| `__CNRCTAB` | 0x108944000 | 2,834,432 | — |
| `__CNSHOP` | 0x108bf8000 | 5,734,400 | — |
| `__CNSHTAB` | 0x109170000 | 2,834,432 | — |
| `__CNADMIT` | 0x109424000 | 5,816,320 | — |
| `__CNADTAB` | 0x1099b0000 | 5,701,632 | — |
| `__CNRECIO` | 0x109f20000 | 57,049,088 | — |
| `__EQFIX` | 0x10d9d8000 | 49,561,600 | — |

### 16.2 纯静态客户端更新手册（无 iOS 设备版）

> 原文：`docs/server-ops/客户端更新包/纯静态更新手册.md`

> 读者：有 **服务端 + Android** 经验，手上**没有任何 iPhone / iPad / Mac**，需要接手更新这个私服客户端。
> 你的职责：在 Windows 上把包改对，并留下**可复核的静态证据**。
> 你不必做：装机、真机联调——那是"有设备的人"的活（边界与回传模板见 §10）。

---

#### 0. 三句话

1. 这个 iOS 包 = 一个 Mach-O 主二进制 + 一个 SWF + 一堆资源。**99% 的更新只是"改二进制里的字符串 + 改 Info.plist + 重签 + 重打包"**，全部能在 Windows 上纯静态完成。
2. 没有设备**不影响你改包**，只影响你"证明它能跑"。所以交付物是：**改好的 IPA + 静态验收报告 + 一张"未验证项"清单**。
3. 游戏已关服，官方不会再有 iOS 新版。**唯一的更新来源是你们自己的 Android 端（APK）**：APK 先改，iOS 跟着对齐（§9）。其余都是查表和替换。

---

#### 1. 你能做 / 不能做（先看清边界）

| 能做（纯静态） | 不能做（必须有设备） |
|---|---|
| 解包、列目录、算 md5、逐文件 diff | 确认游戏能连上你的服务器 |
| 解析 Mach-O：段表、节表、load command、签名结构 | 确认协议字段/顺序是否被服务端接受 |
| 等长替换二进制里的字符串（IP、域名、开关） | 确认 UI 正常、会不会闪退 |
| 改 Info.plist（版本号、包名、ATS、URL scheme） | 抓包看真实请求 |
| 重新打包成合法 IPA | 过越狱检测 / 反调试（要动态 hook） |
| 静态验收（ncmds、段数、签名 blob、字符串断言） | 确认重签后的包能装上（只能确认签名结构合法） |
| 重签（zsign / ldid 都能在 Windows 跑） | 真机签名验证、Apple ID 二次签名 |
| 反汇编 arm64（capstone）定位补丁点 | Frida 动态追踪 |

**结论**：你的产出是"静态合格品"，不是"已验证品"。写报告时把这两者分清楚，比什么都重要。

---

#### 2. 环境（一台 Windows 就够）

| 需要 | 说明 |
|---|---|
| Windows 10/11 | 无需管理员权限 |
| Python 3.9+ | **只用标准库**，不需要 pip、不需要联网 |
| 编辑器 | VS Code / Notepad++（改文档，不改二进制） |
| 可选：capstone | pip install capstone，只在 §9 反汇编时用 |
| 可选：zsign | 重签用（§11），不重签就交给对方签 |
| 不需要 | Xcode / Mac / 越狱机 / ipsw / otool / class-dump |

工具在 tools/ 下，共三个文件：

| 脚本 | 作用 |
|---|---|
| tools/machoinspect.py | 解析 Mach-O：头、load command、段/节表、VA→文件偏移换算、签名 superblob（含 CodeDirectory / entitlements） |
| tools/ipacheck.py | info 画像 / diff 两包逐文件对比 / verify 静态验收（带期望值断言，退出码 0/1） |
| tools/patchipa.py | 等长替换字符串、改 Info.plist、--find 查字符串住哪、保持 zip 结构重新打包 |

另有三个 .bat 包装，双击即可（把路径拖进去）：tools/check.bat（验收）、tools/diff.bat（对比两包）、tools/patch-ip.bat（换 IP）。

---

#### 3. iOS 包 vs Android 包（只讲静态）

| iOS | Android 类比 | 说明 |
|---|---|---|
| .ipa | .apk | 都是 zip；iOS 要求根目录是 Payload/xxx.app/ |
| Payload/xxx.app/worldflipper | lib/arm64-v8a/*.so + classes.dex | **一个文件既是"可执行解释器"又是"业务字节码宿主"** |
| Mach-O | ELF | 段/节结构、load command ≈ program header |
| __TEXT 段 | .text + .rodata | 代码与常量字符串都在这 |
| __TEXT,__const 里的 ABC | classes.dex | 真正的游戏逻辑（Haxe 编译的 AVM2 字节码） |
| __DATA 段 | .data / .bss | 可变数据、ObjC 元数据 |
| Info.plist | AndroidManifest.xml | 但它是 plist，而且大概率是 **binary plist** |
| LC_CODE_SIGNATURE | META-INF/*.RSA + APK Signature Block | 内容是"每页哈希表 + 证书链" |
| 重签 = 整包重算页哈希 | apksigner 重新签名 | **改 1 个字节，原签名即失效** |

四个会让 Android 经验翻车的差异：

1. **签名不是打包时生成的**，是 Apple 发版时签的。你一改二进制，那个签名就废了；必须重签（§11）。
2. **没有热修复、没有 JIT、没有 lib/*.so 随便塞**。想加逻辑只能改二进制/加段（附录3）。
3. **字符串是常量池里的定长数据**，所以替换必须**等长**，否则要重建整个段。
4. **字节码不是 dex**，是 AVM2 ABC（Adobe Flash VM），工具链完全不同（附录5）。

---

#### 4. 先记住这几个数字（本包基线）

| 项 | 值 |
|---|---|
| 主二进制大小 | **280,558,224** 字节（旧版 108,757,200） |
| 主二进制 md5 | a0abaf0d8c5f1f775553260197eef06c（旧版 cdeeaf8397c15142fc06a0721c6c4e86） |
| IPA 大小 / md5 | 185,734,455 / 89046644179d7ae8b123905e79494af1（样例包，仅供参考） |
| load command 数 | **82**（旧版 67） |
| 段数 | **19**（旧版 4） |
| 新增段 | **15** |
| ABC 头偏移换算 | __TEXT/__DATA Δ=0x100000000；15 个新段 Δ=0x100070000；__EQFIX/__LINKEDIT Δ=0x1004c0000 |
| 私服 IP 出现次数 | **490**（其中带 http:// 前缀的 **113**） |
| 旧官方域名残留 | worldflipper.leiting.com 24 次（只是维护公告里 weibo 链接的 referer 参数，不是 API base） |
| 签名 | codeLimit 106,045,280；identifier **com.leiting.wf**；teamID RUH384Q4E8；SHA-1 / 4KB 页 / 25,890 槽；**对新二进制已失效** |

15 个新增段（顺序即文件布局）：

| 段 | 起址 | 大小 | 性质 |
|---|---|---|---|
| __LENS | 0x106524000 | 9,158,656 | 老 ABC 窗口副本 + 记录表 |
| __ABYAUTO | 0x106de0000 | 5,701,632 | 同上（另一份） |
| __CNUPDATE | 0x107350000 | 5,849,088 | 补丁代码 |
| __CNACCT | 0x1078e4000 | 2,834,432 | 8 字节指针槽数组 |
| __HUDSTATE | 0x107b98000 | 16,384 | 小状态块 |
| __CNCACHE | 0x107b9c000 | 5,750,784 | 缓存清理补丁（NSURLCache 逻辑） |
| __CNCTAB | 0x108118000 | 2,834,432 | 指针槽数组 |
| __CNRECORD | 0x1083cc000 | 5,734,400 | 补丁代码 |
| __CNRCTAB | 0x108944000 | 2,834,432 | 指针槽数组 |
| __CNSHOP | 0x108bf8000 | 5,734,400 | 商店/支付相关补丁 |
| __CNSHTAB | 0x109170000 | 2,834,432 | 指针槽数组 |
| __CNADMIT | 0x109424000 | 5,816,320 | **准入（admission）逻辑** |
| __CNADTAB | 0x1099b0000 | 5,701,632 | 指针槽数组 |
| __CNRECIO | 0x109f20000 | 57,049,088 | 老 ABC 窗口副本（约 4 份） |
| __EQFIX | 0x10d9d8000 | 49,561,600 | 补丁代码 + 数据混装（含 __text 节） |

> 游戏已关服：官方 iOS **1.8.4 是最后一版官方包**，上面这张表是它被改造成私服版之后的形态。之后的更新只跟 Android 端走（§9）。

---

#### 5. 三个脚本怎么用（真实输出）

##### 5.1 machoinspect.py：把一个二进制看穿

    python tools/machoinspect.py Payload/worldflipper.app/worldflipper

输出（截断）：

    file            : Payload/worldflipper.app/worldflipper
    size            : 280558224
    cputype/subtype : 0x100000c 0x0 (0x0100000c = arm64)
    filetype        : 2 (2 = MH_EXECUTE)
    ncmds/sizeofcmds: 82 / 9864
    uuid            : 064f8e49fdd9532f8445439ab9f71e6c
    va deltas       : 0x100000000, 0x100070000, 0x1004c0000
    dylibs          : 45
    cryptid         : 0 (0 = not encrypted)

    segment           nsect     vmaddr     vmsize    fileoff filesize   prot   ent
    __PAGEZERO            0 0x00000000 4294967296          0          0    0  0.000
    __TEXT               12 0x100000000  102793216          0  102793216    5  6.621
    __DATA               22 0x106208000    3260416  102793216    2801664    3  4.013
    __LENS                1 0x106524000    9158656  105594880    9158656    5  6.222
    ...

machoinspect.py 二进制 --compare 旧二进制 可以直接出"段表对比"，--json 出结构化报告，写文档很好用。

##### 5.2 ipacheck.py

    python tools/ipacheck.py info   app.ipa
    python tools/ipacheck.py diff   old.ipa new.ipa --md5 table.txt
    python tools/ipacheck.py verify app.ipa --expect-ncmds 82 --expect-segments 19 --expect-string http://1.2.3.4

- info：条目数、app 目录、签名残留文件（_CodeSignature / embedded.mobileprovision / SC_Info）、Info.plist 关键键、主二进制摘要、段名列表。
- diff：条目数变化、**改动文件清单（含大小增减）**、新增/删除条目；--md5 输出全量 md5 表（做交接证据）。
- verify：逐项打印 PASS/FAIL，最后一行 RESULT: OK 或 RESULT: N FAILED，**退出码 0/1**（能当门禁）。

diff 的真实输出（旧包 → 新包，共 **9 个文件**变化）：

    entries        : 3568 -> 3568
    changed        : 9
      Payload/worldflipper.app/Info.plist                       11560 -> 4319      -7241
      Payload/worldflipper.app/META-INF/AIR/application.xml     4693 -> 4687         -6
      Payload/worldflipper.app/asset/production/ios_bundle/23/…  5485 -> 5932       +447
      Payload/worldflipper.app/asset/production/ios_bundle/96/… 46248 -> 54926     +8678
      Payload/worldflipper.app/asset/production/ios_bundle/c7/…    64 -> 69          +5
      Payload/worldflipper.app/asset/production/ios_bundle/ce/…   691 -> 833       +142
      Payload/worldflipper.app/asset/production/ios_bundle/dc/…   466 -> 480        +14
      Payload/worldflipper.app/worldflipper                  108757200 -> 280558224 +171801024
      Payload/worldflipper.app/worldflipper_ios_release.swf   11242032 -> 10023964 -1218068

##### 5.3 patchipa.py

    python tools/patchipa.py app.ipa --find "124.222.203.221"          # 它住在哪、出现几次、上下文
    python tools/patchipa.py app.ipa out.ipa --replace OLD=NEW          # 等长替换（长度不等直接报错）
    python tools/patchipa.py app.ipa out.ipa --set-plist CFBundleVersion=1.8.47
    python tools/patchipa.py app.ipa --replace A=B --dry-run            # 只统计不写文件

它逐个 zip 条目复制（保留压缩方式、时间戳、external_attr），只对命中的条目重新压缩。**不要用 7z/WinRAR 重打包**，那会丢属性/换压缩方式。

---

#### 6. SOP A：换服务器地址（最常见，1 小时）

##### 6.1 规则：**必须等长**

    python tools/patchipa.py in.ipa out.ipa --replace http://1.2.3.4=http://5.6.7.8

为什么等长：这些字符串按**定长常量**被引用，长度一变，后面的偏移、ABC 常量表、段内引用全错位，包就废了。原包作者换 IP 时用的就是等长技巧（见 附录2 的"补零"手法）。

##### 6.2 两种写法都要换

一个 IP 在二进制里有两种形态：

| 形态 | 本包出现次数 | 怎么换 |
|---|---|---|
| 带 scheme：http://124.222.203.221 | 113 | --replace http://124.222.203.221=http://新IP |
| 裸 host：124.222.203.221 | 其余（合计 490） | --replace 124.222.203.221=新IP（长度同为 15） |

**先干跑统计，再落地替换，最后断言：**

    python tools/patchipa.py in.ipa --replace http://124.222.203.221=http://124.222.203.222 --dry-run
    python tools/patchipa.py in.ipa out.ipa --replace http://124.222.203.221=http://124.222.203.222
    python tools/ipacheck.py verify out.ipa --expect-string http://124.222.203.222 --forbid-string http://124.222.203.221

真实输出：

    replacements:
      http://124.222.203.221 -> http://124.222.203.222   x113
    written: out.ipa 188034291 bytes

##### 6.3 新地址长度不一样怎么办（原包作者的办法）

1. **降协议**：https:// → http://（少 1 字节），用 http://0@host/ 之类补回长度；
2. **用 userinfo 补零**：http://<N 个 0>@124.222.203.221:80/<原路径> —— 既补齐长度，又让 URL 解析正常；
3. **改端口**：host:80 / host:8080，靠端口位数吃掉差值；
4. 都不行就**换一个同长度的域名**（DNS 指向你的服务器），别改二进制长度。

> 这些都是"用 URL 语法吸收长度差"，不是黑魔法。附录2 有 40+ 条替换的完整对照。

---

#### 7. SOP B：换版本号 / 包名（10 分钟）

    python tools/patchipa.py in.ipa out.ipa --set-plist CFBundleVersion=1.8.47 --set-plist CFBundleIdentifier=com.your.wf

要点：

- Info.plist 是 **binary plist**，脚本自动保持原格式（bplist → bplist），**别用文本编辑器改**。
- CFBundleVersion（内部号，服务器/日志常用）和 CFBundleShortVersionString（展示号）是两回事，本包是 1.8.46 / 1.8.4。
- 改完 plist 大小会变（bplist 重排），**不影响运行**，反正签名要重签。
- 服务端如果校验 client_asset_version，常见正则是 ^\d+\.\d+\.\d+$（三段数字），四段会被拒。
- 想改 URL scheme / ATS，同样用 --set-plist；CFBundleURLTypes 是数组，脚本用竖线分隔多个值。

---

#### 8. SOP C：静态验收清单（每次交付前跑）

    python tools/ipacheck.py verify out.ipa --expect-ncmds 82 --expect-segments 19 --expect-string http://你的IP --forbid-string http://对方IP

| # | 检查项 | 期望 |
|---|---|---|
| 1 | Payload/*.app 存在 | 是 |
| 2 | Info.plist 可解析、有 CFBundleIdentifier/Executable | 是 |
| 3 | ncmds == 82、段数 == 19 | 是 |
| 4 | cryptid == 0（已脱壳） | 是 |
| 5 | 签名 blob 在文件内、superblob 可解析（6 个子项） | 是 |
| 6 | 含新地址、不含旧地址 | 是 |
| 7 | 包内无 _CodeSignature/（重签前正常） | WARN 可接受 |
| 8 | 条目数 3568、无 0 字节条目 | 是 |
| 9 | 报告写明"未验证项"（§10） | 必须 |

通过时最后两行长这样：

    WARN no _CodeSignature/ in package (expected for a repacked build; sign before install)
    RESULT: OK

**验收通过 ≠ 能跑**。它只证明"包结构没被你改坏"。

---

#### 9. SOP D：跟 Android 端（APK）同步（唯一硬活）

**前提**：游戏已关服，官方不会再有 iOS 新版。iOS 这边最后一次官方包就是 1.8.4，之后所有改动都来自你们自己的 Android 端——**APK 先改，iOS 跟着对齐**。所以这里的"同步"不是等官方发版，而是把 APK 的改动翻译成 iOS 包的等价改动。

##### 9.1 为什么不能直接搬

Android 端的改动可能落在 java/smali 层，iOS 端是 hxcpp 编出来的 arm64 + AVM2 ABC，两边**没有一一对应的代码结构**。能搬的是"数据"，不能搬的是"逻辑"：

| APK 里改了什么 | iOS 对应物 | 纯静态能否搬 |
|---|---|---|
| 服务器地址 / 端口 | 主二进制里的定长字符串 | 能，等长替换（§6） |
| 版本号 / 渠道号 / 包名 | Info.plist | 能，--set-plist（§7） |
| 文案、图片、配置表 | asset/ 或 SWF 内资源 | 能；尺寸变了要同步改引用 |
| 权限 / ATS / URL scheme | Info.plist | 能 |
| 新增一个接口调用 | ABC 里 pinball.remote.* 的调用序列 | 不能直接搬：要改 ABC 或原生层 |
| 新增界面 / 新流程 | ABC + SWF | 不能直接搬 |
| 防调试 / 校验逻辑 | 原生层（ObjC / hxcpp） | 要读汇编改二进制 |

**一条命令定性质**：

    python tools/patchipa.py app.ipa --find "要改的字符串"

出现次数 > 0、上下文是地址/版本/文案 → 能静态搬；出现 0 次 → iOS 端根本没有这个东西，属于"新增实现"。

##### 9.2 同步流程（每次都一样）

1. **看 APK 变了什么**：旧/新 APK 各解一遍（jadx 或 apktool），diff 出三类改动——地址与端口、版本号与渠道、新增功能与文案。
2. **列变更清单**：逐条按 9.1 的表判定"能静态搬 / 要改代码"。
3. **iOS 侧定位**：patchipa.py --find 查字符串住哪；出现在主二进制 → 等长替换；只出现在 asset/SWF → 换资源；都没有 → 标"需新增"。
4. **改完自检**：ipacheck.py verify（结构）+ ipacheck.py diff（对比改动前后，只该出现你改的文件）。
5. **对齐协议**：服务端接口是同一套（数据C_接口清单.csv / 附录2）。Android 端能跑通 = 参数和顺序是对的；iOS 只要地址、版本、包名对上，协议层不用重写。

##### 9.3 各类改动的工时

| 改动 | 工时 | 说明 |
|---|---|---|
| 换地址 / 端口 | 10 分钟 | 等长替换 + verify（§6） |
| 换版本号 / 包名 | 10 分钟 | --set-plist + verify（§7） |
| 文案 / 同尺寸图片 | 30 分钟 | 替换条目，注意 md5 会变 |
| 新增功能（已有接口） | 数天 | 要改 ABC 调用序列或原生层 |
| 新增功能（新接口） | 数天~数周 | 服务端与 iOS 两边都要加 |
| 段表 / 补丁点重排 | 数周 | 必须读汇编，建议向原作者要生成工具 |

##### 9.4 三个提醒

- **别等官方 iOS 新版**：已关服，没有新版；基线就是 1.8.4 + 现有 15 段。
- **不要改段表结构**：除非明确要加段；段位置、vaDelta 一动，所有常量引用都要跟着改。
- **两边差异不是 bug**：Android 可以热更新/动态加载，iOS 只能整包替换 + 重签。

> 需要读汇编时看：附录3_原生层分析.md（15 段怎么工作）、数据A_457条跳转表.csv（callsite → 注入函数）、数据D_新增字符串.txt（按关键字找功能）。

---

#### 10. 交接边界：没设备时怎么保证质量

##### 10.1 你交付什么

1. out.ipa（结构合法的包，可能未签名，或你用 zsign 签过的）
2. 静态验收报告.txt（ipacheck verify 的完整输出 + diff 的改动清单）
3. 未验证项.md（照抄下面模板，勾掉你能确认的）

##### 10.2 必须由有设备的人做（把这张表发给他）

| 项目 | 具体动作 | 回传什么 |
|---|---|---|
| 安装 | Sideloadly / Azule / TrollStore 装包 | 报错文本或截图 |
| 启动 | 冷启动到登录/公告界面 | 首屏截图 + 是否闪退 |
| 联网 | 看是否连上你的服务器 | 服务端日志里的请求 URL + 状态码 |
| 报错 | 若失败，记下客户端提示 | 客户端弹窗文字/错误码 |
| 崩溃 | 若闪退 | 崩溃日志（设置 → 隐私 → 分析与改进 → 分析数据） |

##### 10.3 未验证项模板（复制到报告里）

    [ ] 能否安装（需设备）
    [ ] 能否启动到首屏（需设备）
    [ ] 是否连上 http://<你的IP>/api/index.php（需服务端日志 + 设备）
    [ ] 准入协议（challenge→handshake）是否通过（需设备 + 服务端日志）
    [ ] 登录/进游戏（需设备）
    [ ] 是否有越狱/调试检测（需设备）

---

#### 11. 重签（Windows 上可以纯静态做）

改一个字节，原 Apple 签名就废了（签名 = 对每 4KB 页算哈希再签名）。两条路：

**A. 自己签（zsign / ldid）**

    # zsign：把未签名 IPA 用你的证书重签（需要 .p12 + .mobileprovision）
    zsign -k cert.p12 -p password -m app.mobileprovision -o signed.ipa out.ipa

    # 或者 ad-hoc（越狱设备 / TrollStore 用，免证书）
    ldid -S Payload/worldflipper.app/worldflipper

注意：zsign 签完，CodeDirectory.identifier 会从 com.leiting.wf 变成你证书的 identifier，codeLimit / 槽数也变 —— 这正常。**签完请重跑一遍 ipacheck verify**（此时 _CodeSignature 应该出现）。

**B. 交给有设备的人签**

Sideloadly / Azule / AltStore 用 Apple ID 现签现装，你只要保证包结构没坏。对方设备若支持 TrollStore，可以免签直接装（用 CoreTrust 漏洞）。

---

#### 12. 硬坑 12 条（无设备版）

1. **别用 7z/WinRAR 重打包**：会换压缩方式、丢 external_attr，Apple 侧可能直接拒绝。用 patchipa.py 或 python 的 zipfile。
2. **Info.plist 是 binary plist**，文本编辑器一改就坏。用 --set-plist。
3. **等长替换是硬约束**，长度不等 patchipa.py 直接报错 —— 这是保护你，不是刁难。
4. **490 处 vs 113 处**：带 http:// 前缀的只有 113 处，剩下是裸 host 或已"洗过"的占位（xxx.xxx.xxx）。两种都要想到。
5. **worldflipper.leiting.com 还在（24 次）**：那只是维护公告弹窗里 weibo 链接的 sudaref 参数，**不是 API base**。别拿它当"没洗干净"的证据；--forbid-string worldflipper.leiting.com/（带斜杠）才是 0 命中。
6. **注入段是逐字节副本**（__CNRECIO 里同一窗口约 4 份）：改一处不够，必须全局替换，脚本默认全局。
7. **签名必废**：重签前装不上是正常现象，别怀疑自己改坏了包。
8. **不要动 load command / 段表**：除非你要加段；动了就要同步所有 VA 引用。
9. **SWF 两版只差 20 字节**（BuildInfo 与 hash 桩），想靠改 SWF 改逻辑基本白费力气，见附录5。
10. **不要带 __MACOSX/、.DS_Store** 进包；解包后先清理再重打包。
11. **重打包后条目数必须还是 3568**（diff 会告诉你），少一条就说明工具换掉/丢了文件。
12. **路径尽量用 ASCII**：中文名能跑，只是控制台按 GBK 显示乱码，容易误判文件名。

---

#### 13. 术语速查

| 术语 | 一句话 | Android 类比 |
|---|---|---|
| Mach-O | iOS 可执行文件格式 | ELF |
| 段 / 节 | 内存映射单位 / 段内子块 | segment / section |
| LC_* | 头部的一条条"元数据指令" | program header |
| LC_CODE_SIGNATURE | 指向签名 blob | APK Signature Block |
| CodeDirectory | 每页哈希表 + codeLimit + identifier | v2 签名摘要表 |
| entitlements | 权限声明（推送、关联域、appid） | 权限 + 证书属性 |
| AVM2 / ABC | Flash 虚拟机 / 其字节码格式 | dex |
| hxcpp | Haxe→C++ 的运行时 | 无直接对应 |
| zsign / ldid | Windows/Linux 可跑的签名工具 | apksigner |
| TrollStore | 用 CoreTrust 漏洞免签安装 | 免 root 装改包 |

---

#### 14. 风险与合规

- 这是**未授权私服客户端**：绕过官方计费与服务，通常侵犯著作权 / 违反用户协议；运营有法律风险，涉及支付与用户数据更甚。
- 包里的签名是**搬运的原厂商店签名**，对新二进制已失效；分发属于篡改/伪造签名范畴。
- 建议范围：**离线逆向研究**；若要继续维护，先取得授权，且不要接真实支付、不收集用户凭证。

---

#### 15. 交接清单

**你手上应该拿到：**

| 文件 | 作用 |
|---|---|
| 纯静态更新手册.md | 本文 |
| 附录1_逆向报告.md | 全局逆向结论（包差异、516 处补丁、URL 劫持、功能清单） |
| 附录2_接口契约.md | 私服服务器协议：准入流程、HMAC 密钥、532 个接口 |
| 附录3_原生层分析.md | 15 段怎么工作、指针表、几个关键补丁函数 |
| 附录4_包文件与签名.md | 9 个改动文件、签名结构、资源逐字节比对 |
| 附录5_SWF分析.md | SWF/ABC 结构、284 个桩、BackgroundWorker |
| 数据A_457条跳转表.csv | (callsite → 注入函数 → 原函数) |
| 数据B_URL替换表.txt | 124 条 URL 改写对照 |
| 数据C_接口清单.csv | 163 组 / 532 个 pinball.remote.* |
| 数据D_新增字符串.txt | 1.9MB 新包独有字符串（找功能用） |
| 数据E_方法报文长度.json | 方法 → 字节长度（对协议有用） |
| 数据G_字符串差异.txt | 两版字符串差异 |
| tools/*.py、tools/*.bat、基线.json | 静态工具与基线数值 |

**已知未决（写进报告，别假装解决了）：**

1. 4,389,312 B 高熵 __LINKEDIT 新块的用途（疑似元数据，非代码）。
2. 5 个指针表段（__CN*TAB）的 key 语义（已确认是稀疏函数指针数组）。
3. __CNADMIT 里准入逻辑的完整状态机（协议层已知，代码层部分）。
4. __EQFIX 里 94% 与 __TEXT.__const 相同的那部分的用途。
5. 3 处"整体打桩 return 0"的原函数（0x100312230 等）到底关了什么功能。
6. SWF 里 284 个 24 字节桩的哈希算法（未与任何一种 sha1 切片命中）。


---
