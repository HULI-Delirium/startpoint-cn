# 附录3 · 原生层分析（主二进制逆向对比）

> 存档：一次性的逆向/交付记录，不是操作手册。上级：[iOS 客户端更新](../专题/客户端更新-iOS.md) ｜ 索引：[README](../README.md)

### 16.5 附录3 · 原生层分析（主二进制逆向对比）

> 原文：`docs/server-ops/客户端更新包/附录3_原生层分析.md`

> 对比对象
> - OLD：`\old\Payload\worldflipper.app\worldflipper`（1.8.4，108,757,200 B）
> - NEW：`\new\Payload\worldflipper.app\worldflipper`（CFBundleVersion 1.8.46，280,558,224 B）
> 工具：Python 3.14 + capstone 5.0.7（无 otool/lief/llvm-objdump）。全部结论只用字节级证据；未证实项已标注。
> 脚本：`scripts\macho_lib.py`、`dis_lib.py`、`d6_hud.py`(HUDSTATE)、`d9_tab.py`、`e1_branchscan.py`、`e5_stubtable.py`、`f1_amf3.py`、`f2_schema.py`、`g3_eqfix.py`、`h1_xref.py`、`h2_xref_fast.py`
> 中间数据：`dt_schema_structs.json`、`dt_api.json`、`dt_url_xref.json`

---

#### 0. 一个必须先说的坑：VA↔文件偏移不是单一线性关系

新二进制在 `__DATA` 之后插入 15 个段，且 `__DATA` 的 vmsize(0x31c000) > filesize(0x2ac000)（0x70000 零填充），于是**每段的 (vmaddr - fileoff) 常量不同**：

| 段 | vmaddr | fileoff | vmaddr-fileoff |
|---|---|---|---|
| `__TEXT` / `__DATA` | 0x100000000 / 0x106208000 | 0 / 0x6208000 | **0x100000000** |
| `__LENS`…`__CNRECIO`（14 段） | 0x106524000 … 0x109f20000 | 0x64b4000 … 0x9eb0000 | **0x100070000** |
| `__EQFIX`、`__LINKEDIT` | 0x10d9d8000、0x11091c000 | 0xd518000、0x1045c000 | **0x1004c0000** |

若一律用 `va-0x100000000` 取数会读到隔壁段（我前期就因此把 `__LENS` 的跳板表读成了 `__ABYAUTO` 的字符串）。**正确做法**：按所属段 `off = seg.fileoff + (va - seg.vmaddr)`。

---

#### 1. 15 个自定义段的定性

判据：香农熵、段首/中段反汇编连贯性、64B 探针在 `__TEXT.__const`/`__text` 中的命中率、magic、8 字节指针密度。
（教训：用"每 4B 是否可解码"或"coverage 求和"判代码/数据**无效**——ARM64 几乎任意 4 字节都能解出一条指令，capstone 线性扫描遇首个非法即停。）

| 段 | 大小 | 熵 | 性质 | 关键证据 |
|---|---|---|---|---|
| `__LENS` | 9,157,744 | 6.685 | **数据为主 + 尾部 7.4KB 是跳板表** | 头部 `10 00 2e 00 fa 2c e8 07…` 为 ULEB/位反转哈希表 + 字符串池；`[0xa000,0x28b099]` 与 NEW `__TEXT.__const[0x59b8d03…]` **逐字节相同（identical run 0x281099 ≈ 2.6MB）**；`+0x8ba000..+0x8bbc70` 是 16B 跳板三元组（见 §3） |
| `__ABYAUTO` | 5,700,320 | 6.188 | 纯数据 | 64B 探针 100% 命中 NEW `__const`；无 `stp` 序言；无 magic |
| `__CNUPDATE` | 5,849,041 | 6.239 | 代码头（≈128KB）+ 数据 | 段首 `f6 57 bd a9`=`stp x22,x21,[sp,#-0x30]!`；探针 97% 命中 `__const` |
| `__CNACCT` | 2,833,104 | 2.203 | **指针表** | 与 `__CNCTAB` 同构（见 §1.1） |
| `__HUDSTATE` | 3,088 | 1.633 | **单个函数的完整代码体（3,088B）+ 浮点常量池** | 见 §3.3 |
| `__CNCACHE` | 5,735,236 | 6.179 | 代码头 + 数据 | 段首 `stp x22,x21,[sp,#-0x30]!`；入口 hook 体在 `+0x26c0`（§3.2） |
| `__CNCTAB` | 2,833,360 | 2.203 | **指针表** | 见 §1.1 |
| `__CNRECORD` | 5,729,099 | 6.193 | 代码头 + 数据 | 段首 `e9 23 b9 6d fc 6f 01 a9`=`stp x28,x27,[sp,#-0x60]!`+`stp x26,x25,[sp,#0x10]`；探针 100% |
| `__CNRCTAB` | 2,833,776 | 2.203 | **指针表** | 同 `__CNCTAB` |
| `__CNSHOP` | 5,732,527 | 6.197 | 代码头 + 数据 | 同上序言；探针 99% |
| `__CNSHTAB` | 2,834,000 | 2.203 | **指针表** | 同 `__CNCTAB` |
| `__CNADMIT` | 5,807,816 | 6.217 | **代码头（≈80KB）+ 私服协议字符串池 + 配置表** | `http://124.222.203.221/client-admission/…`、`cn.admission:ClientAdmission`（§5） |
| `__CNADTAB` | 5,696,240 | 2.201 | **指针表 ×2 份** | 0x570000 B 里 qword 数正好 2×354,304+（见 §1.1） |
| `__CNRECIO` | 57,046,304 | 6.117 | **混合**：深部有大量真代码（171 个跳板指向它）+ 数据 | 跳板目标 `__CNRECIO+0x17be870`、`+0x18273a0` 等处都是标准 hxcpp 函数序言 |
| `__EQFIX` | 49,546,212 | 6.234 | **注入代码段**（202 个跳板指向它）+ 数据 | `+0x4000`、`+0x4500`、`+0x4620` 均为 hxcpp 函数 | 

**没有任何段含 ELF/SWF/PNG/SQLite/GZIP/ZIP 真 magic**（`__CNRECIO` 内 2 处 JPEG 疑似误命中，未证实）。除 5 个 `__CN*TAB` 与 `__HUDSTATE` 外，其余段 51%~100% 的 64B 片段能在 **NEW `__TEXT.__const`** 里找到完全相同的副本，而在 `__TEXT.__text` 中命中率 0% → **新段主体是把 `__const`（hxcpp 字符串/类型表）分片复制，再追加私服新串**，不是新写的 C++ 数据。

##### 1.1 `__CN*TAB` 是什么：稀疏函数指针槽表，**不是重定位表**

对 5 个 TAB 段做整段 qword 统计（每段 0x2b4000 = 354,304 个 qword）：

| 段 | qword 数 | 落在镜像 VA 内的指针 | 互异 | 全零 qword | `0xFFFFFFFF00000000` qword |
|---|---|---|---|---|---|
| `__CNCTAB` | 354,304 | 92,718 | 92,717 | 160,395 | 101,191 |
| `__CNACCT` | 354,304 | 92,709 | 92,708 | 160,413 | 101,182 |
| `__CNRCTAB` | 354,304 | 92,733 | 92,732 | 160,365 | 101,206 |
| `__CNSHTAB` | 354,304 | 92,741 | 92,740 | 160,349 | 101,214 |
| `__CNADTAB` | 712,704 | 186,210 | 93,763 | 323,338 | 203,156 |

- 三类取值之和**恰好等于 qword 总数** → 每个槽只可能是「指针 / 0 / `0xFFFFFFFF00000000`」三者之一。
- 指针目标分布：`__TEXT` 92,548、`__CNUPDATE` 121、`__LENS` 33、`__CNCACHE` 12、`__CNRECORD` 2、`__ABYAUTO`/`__HUDSTATE` 各 1；低 4 位均匀（0:22607 / 4:23010 / 8:23533 / 12:23568）→ 4 字节对齐的**代码地址**。
- 抽前 20 个目标逐个反汇编，**全部是函数序言**（`stp x20,x19,[sp,#-0x20]!`、`stp x24,x23,[sp,#-0x40]!`、`stp d9,d8,[sp,#-0x60]!`…），前 40 个集中在 `__TEXT` 0x104481958..0x104484c2c 一带。
- 槽间距统计（按相邻指针槽索引差）：gap=1 占 19,754/20,000 → **指针是成段连续填充的槽**，不是按地址排序的搬迁表。
- 判定：**不是 LC 重定位/rebase 表**（未排序、有重复、混合哨兵值、26% 填充率也不符合 fixup 的 1:1 要求），而是「以函数指针为值、0/`0xFFFFFFFF00000000` 为空闲标记」的**稀疏槽数组**（形如 `array[u32 key] = fnptr`，高 32 位 `0xFFFFFFFF` 是很典型的 "empty/-1" 标记）。5 个模块各带一份几乎相同（互异指针只差 10~30 个）的副本，`__CNADTAB` 连放两份。
- 语义（字段级）：**未证实**。可能的用途是「按字符串 ID / 类 ID 查构造/解析函数的哈希槽表」——因为同目录的 payload 段里成片是 hxcpp 类型名与字段名，私服层很可能用它做「类型名→反序列化函数」的快查。要证实需要看写入方（`__CNCACHE`/`__CNADMIT` 头部代码里对这些 VA 的 `adrp+add`）——本轮未完成。

---

#### 2. 关于"AMF3"：**不是 AMF3**，是 hxcpp 的字符串池/类型签名表

##### 2.1 证伪证据
- `__CNADMIT` 里 `SP-ADMISSION` 附近的实际字节（单字节 U29 长度前缀 + UTF-8）：
  `ClientAdmission.as$12:anonymous raise ClientAdmission cn.admission:ClientAdmission 	lifecycle lastTick elapsed queues connects retryAction …`
  `*"pinball.remote.assistant.AssistantResponse"`、`:haxe.ds.Option<Array<pinball.common.data.save.UserNotice>>`、`{ previous_unison_character_ids : Array<…> }`
- **AMF3 对象流的判据全部不成立**：全库 `0x0b + "pinball."`（traits-ext 后紧跟类名）出现 **0 次**；`0x0a 0x0b` 只在 `__CNRECIO` 有 652 次随机命中（1/65536 期望值量级，噪声）；更决定性的：AMF3 里**不可能出现 `haxe.ds.Option<Array<…>>` 这种 Haxe 泛型语法**、也不会出现 `ClientAdmission.as$12:anonymous` 这种 hxcpp 的 `__FILE__$` 栈帧标记。
- 旧版同样有这张表：OLD `haxe.ds.Option<Array` 出现 46 次（首个 @0x59b8da8），NEW 出现 **1,104 次** —— 多出来的全在新段的 `__const` 副本里。
- 结论：**"U29+UTF-8" 是 hxcpp 编译期字符串常量池 / 类型签名表**（hxcpp 用单字节/多字节长度前缀存 string literal 与 `typeString`），与 AMF3 wire format 无关。私服要的 schema 就藏在这张表里，而不是在 AMF3 帧里。

##### 2.2 已抽取的 schema（`dt_schema_structs.json`、`dt_api.json`）
- 匿名结构签名 `{ f : T, … }`：**4,825 条（NEW）/ 4,604 条（OLD）**，NEW 独有 222 条 → 这是最直接可用的「字段名→类型」schema。
- `pinball.remote.*` 方法组 **49 个**（2 段式：`attention.action`、`common.user`、`equipment.sell`、`event.rush`、`follow.add`…），叶子类型 **207 个**；全库 `pinball.*` 类名 6,018 个（出现 182,330 次），Top：`pinball.common.ds.Maybe`(920)、`pinball.master.generated.CharacterId`(690)、`pinball.scene.battle.battle`(414)…
- hxcpp 源文件标记（`*.as$行:函数`）仅 8 个：`PlayerLogin.as`×1029、`ClientAdmission.as`×221、`AbyssRecordDetails.as`×76、`AdmissionSession.as`×68、`AbyssDetails.as`×42、`BattlePackSlicer.as`×8、`XMLNotifier.as`×1、`builtin.as`×1。
- 注意：这是**字符串池**（按每个 TU 首次出现顺序排），不是「类→字段」的绑定表；严格绑定需要解析每个类的 `__boot`/`__Field`，本轮未做。**能否从池序推断类字段：未证实**（局部看 `pkg:Class` 后紧跟一串字段名/类型串，但无显式边界）。

##### 2.3 注入模块（私服侧）类清单（字符串池实证）
`cn.account.PlayerLogin`、`cn.admission.ClientAdmission`、`AdmissionSession`（同文件）、`cn.startpoint.startup`、`cn.ui.AbyssRecordDetails`、`AbyssDetails`、`BattlePackSlicer`、`XMLNotifier`。
`ClientAdmission` 的字段名（池中相邻串）：`lifecycle / lastTick / elapsed / queues / connects / retryAction / attempts / loads / ensure / raise / FALLBACK`。

---

#### 3. 注入代码如何被执行

##### 3.1 `__mod_init_func` 没有新增入口
`__mod_init_func`（addr 0x1064b1328，size 72B = 9 个指针）在 OLD/NEW **逐字节相同**：
`0x100034d18, 0x10003bd18, 0x100135e9c, 0x1003f575c, 0x1003f5dfc, 0x10045cfd8, 0x1004af8e4, 0x100539278, 0x1005531c8`。
→ **注入层不是靠修改构造器列表启动的**（任务书里"3 条"是误传）。LC_MAIN 亦未变。

##### 3.2 真正的机制：`__text` 入口 4 字节内联 hook → `__LENS` 尾部跳板 → `__CNRECIO`/`__EQFIX`
在 554 个补丁区间内反汇编 NEW 侧，命中 **456 条 `b` + 1 条 `bl` 指向新段**（另有 0 条指向 `__TEXT` 外部其他位置）。按目标段：

| 目标 | 数量 | 说明 |
|---|---|---|
| `__LENS`（+0x8ba000~+0x8bbc70） | 371 | **跳板表**：每 16B 一个 `adrp x16,#page; add x16,x16,#off; br x16; nop` |
| `__CNUPDATE` / `__CNSHOP` / `__CNADMIT` / `__CNCACHE` / `__CNRECIO` / `__EQFIX` 段内 | 85 | 直接进注入函数体或更深跳板 |

`__LENS` 尾部的 16B 三元组解散后：**202 个 → `__EQFIX`，171 个 → `__CNRECIO`**（例如 `stub 0x106dde520 → __CNRECIO+0x17be870`、`stub 0x106ddefd0 → __EQFIX+0x4000`；落点全是标准 hxcpp 函数序言 `stp x28,x27,[sp,#-0x60]!` 等）。

入口被改写的同时，**原第一条指令（通常是 `stp d9,d8,[sp,#-0x40]!` 这类保存 callee-saved 的序言）被搬进 hook 体末尾重放**，例如
`site=0x104a27b98`：OLD `stp d9,d8,[sp,#-0x40]!` → NEW `b #0x106ddf2f0`，跳板处先 `…` 再 `stp d9,d8,[sp,#-0x40]!; b site+4`。

`__CNCACHE+0x26c0`（被 `0x1001122f0` 的 hook 指向）是**带参数透传的入口 hook 模板**：
```
0x107b9e6c0  stp x29,x30,[sp,#-0x60]! ; stp x0,x1,[sp,#0x10] ; stp x2,x3,[sp,#0x20]
             stp x4,x5,[sp,#0x30]  ; stp x6,x7,[sp,#0x40] ; mov x29,sp
             bl  #0x107b9e700                      ; ← hook 体（观测/记录，参数原样）
             ldp x0,x1 … ldp x6,x7 ; ldp x29,x30,[sp],#0x60
0x107b9e6f0  stp x22,x21,[sp,#-0x30]!             ; ← 重放被覆盖的原第一条指令
0x107b9e6f4  b   #0x1001122f4                      ; ← 回原函数+4
0x107b9e6f8  udf #0 ; udf #0
```
这是**自研 inline-hook 框架**的典型产物（"保存 8 个参数寄存器 → 调 hook → 恢复 → 重放序言 → 跳回"），与 Dobby/Substrate 的 trampoline 形制一致，但 `__LENS` 尾部用 **adrp/add/br 的 16B 绝对跳板**（`__EQFIX`/`__CNRECIO` 相距 >128MB，`b` 的 ±128MB 不够）——说明生成器会**按距离自动选 `b` 或绝对跳板**，这是自制工具而非通用库的特征。

##### 3.3 `__HUDSTATE` 全解（3,088 B）
- 入口 4 字节被改：`0x107b98000: 3c 84 ee 14` = `b #0x10b7390f0` → **`__CNRECIO+0x18190f0`**（该地址未及反汇编，**语义未证实**）。原指令由尾部收尾反推为 `stp x28,x27,[sp,#-0x60]!`。
- `+4` 起是一个**完整的 hxcpp 编译函数**：序言 `stp x26,x25,[sp,#0x10] / stp x24,x23,[sp,#0x20] / stp x22,x21,[sp,#0x30] / stp x20,x19,[sp,#0x40] / stp x29,x30,[sp,#0x50] / add x29,sp,#0x50 / sub sp,sp,#0x20`；尾部 `ldp … ; ldp x28,x27,[sp],#0x10? … ret`，`0x107b98ae0: ret`，返回值 **`mov w0,#4`**。
- 语义（逐指令实证）：
  - x20=调用帧：`ldr x8,[x20,#0x10]; ldr x23,[x8,#0x30]; ldr x19,[x23,#8]` 后 `str x9,[x19,#0x60]` / 恢复 —— 这是 hxcpp 的 **StackContext/异常帧链压栈**（`[ctx+0x60]` 是 try/catch 链指针）。
  - x21=this；访问字段 `[x21,#0x48]`（→`+0x60` int）、`[x21,#0x50]`、`[x21,#0x38]`、`[x21,#0x60]`（→`+0xb0/+0xf8/+0x108/+0x120/+0x140/+0x148`）、double 字段 `+0x68/+0x70/+0x78`。
  - 大量 `mov w1,#0x10000; movk w1,#0x6c79` 形态的 **hxcpp 字段 hash 常量**（`0x6c79xxxx`）+ `bl 0x100a26130`（`__Field`/`__GetField` 取值）；静态字段用超长位移 `mov w9,#0x80000; movk w9,#0x500` → `0x80500` 等（`0x821e8 / 0x4fe70 / 0x4fa00 / 0x4f9b8 / 0x4f9c0 / 0x87c98 / 0xca5e8`）。
  - 调用 `0x100a268c0`(Object 构造/Dynamic 分配)、`0x100a267c0`(Double 比较)、`0x100a2676c`(throw)、`0x10050a8e8`(hx::Throw/静态初始化守卫) 等。
  - 分支：`ldr w8,[x21,#0x28]` 与 w22 比较（`b.ge`），多处 `cbz`，末尾 `str w22,[x21,#0x28]`；`mov w0,#4` 后返回 → **返回 4 的"状态机/流程步进"函数**（4 = 枚举值或帧数）。
  - 函数内浮点常量就在本段：`ldr d1,[x10,#0xc00]`、`ldr d0,[x9,#0xbf0]`、`#0xbe0/#0xbd0/#0xbc0/#0xbb0` → 段尾 `0xbb0~0xc10` 是 **double 常量池**（即本段=copied 函数体 + 其 literal pool，中间 `0x107b98bac/0x107b98bb0` 处 `udf #0` 填充）。
- 定性：`__HUDSTATE` 不是"状态机"段，而**恰好是一个被整体搬迁的 HUD 相关函数（含其 double 常量池）**；入口 `b` 指向 `__CNRECIO`，说明这套工具会把"要改的函数"整体搬到新段，并在原位置/新位置留跳板。HUD（`pinball.scene.battle.battle.hud`）在类型表里出现 184 次，与私服"战斗内显示服务端状态"的用途吻合（**用途判断置信度中**）。

##### 3.4 fixups / `__DATA` 指针
- `LC_DYLD_CHAINED_FIXUPS` 头解不出合法值（OLD dataoff=0x64b4000 size=0x9de0，NEW dataoff=0x1088e440 size=0x2418e；前 128B 两版相同，但 version/starts 字段非法），`LC_DYLD_EXPORTS_TRIE`(OLD) dataoff=0x1122f0 且 size=0 → LC 区疑似被工具重写过，**chained fixups 是否覆盖新段：未证实**。
- 旁证：`__DATA` vmsize 比 OLD 大 0x64000；`__DATA.__const`/`__data` 内容有差异（`__objc_*` 全部相同）。
- 朴素 8B 扫描：`__DATA` 中有 460 个值落在新段 VA 区间（如 `0x10ef79a20`→`__EQFIX`、`0x107350000`→`__CNUPDATE` 首地址）；因未解 fixup，这些**可能只是巧合，未证实**。

---

#### 4. `__TEXT` 原地补丁定位

- 逐字节 diff `__TEXT[0:102,793,216]`：差异 **5,519,434 B = 5.37%**；gap≤64 合并后 **554 个区间**；尺寸分布：≤4B **501**、5–16B 7、17–64B 23、65–256B 9、257–1KB 4、>1KB 10。
- 16KB 页级地图：`__text` 内约 **150 个孤立 1~4 页的 DIFF 岛**（VA 0x100000000–0x1053c000），其余全 SAME → **典型的"原地打补丁"，不是重编译**。另有：`0x5880000..0x588c000`(3 页)+`0x5894000` = `__cstring` 私服串；`0x59b0000..0x5f2c000`(351 页) = `__const` 大改；`0x61a0000..0x6208000`(26 页) = `__unwind_info`。
- 自动分类（capstone，窗口 ±96B）：MIXED 461、?none 49、ASCII 31、FUNC_REPL 11、IMM 2、ADRP/ADD 0、BL_TARGET 0。
  - `?none` 里的巨块（0xb9c 7952B、0xb2 993B、0x59b5b5b 3,050,432B、0x5cfe3a9 2,283,703B、0x61a08fc 423,676B）**不是代码**：前三者是 load command 区位移，后者是 `__const` 的 hxcpp 静态表 / `__unwind_info`（工具会重排，导致区间内持续累积位移，例如探针 0x59b6b5b → 0x59b6b63(+8)、0x5cff3a9 → 0x5d00369(+0xFC0=4032)）。
- 语义已判读的代表性补丁：
  1. **反调试"写 0 地址陷阱"被 nop**（多处，≥6）：OLD `09 01 00 b9`=`str w9,[x8]`，前文 `mov x8,#0; mov w9,#0xbeef; movk w9,#0xdead,lsl#16` → 向地址 0 写 0xdeadbeef 自杀；NEW `1f 20 03 d5`=`nop`。命中 `0x0000b00c / 0x0008e6f0 / 0x00256b30 / 0x004932d4 / 0x004ac098 / 0x004ac578`。
  2. **整函数打桩为 return 0**（11 个 FUNC_REPL 里最典型）：`0x100312230` OLD `fc 6f bd a9`=`stp x28,x27,[sp,#-0x30]!`（0x210 栈帧的大函数，内部走 `0x1057dcca0/0x1057dcda0` 等 ObjC stub、引 `__DATA` 全局 `0x1064146a8/0x1064146b0`）→ NEW `00 00 80 d2 c0 03 5f d6`=`mov x0,#0; ret`（+`nop;nop`）。**这是"功能禁用"而非 hook；具体被禁功能未证实**（其周边有 `'\ \t]*  ( \x0D\x0A )? '` 这类正则串，疑与 XML/URL 解析相关）。
  3. **入口 inline hook**（456 处）：见 §3.2。
  4. **虚调用改道**：`0x102dbfa08`/`0x102dc99c4` OLD `ldr x8,[x21,#0x10]; ldr x1,[x8,#0x288]; ldr x8,[x1,#0x10]; ldr x8,[x8,#0x50]; blr x8` → NEW `mov x0,x21; mov x1,x19; adrp x16,#0x103d51000; add x16,x16,#0x8a0; blr x16`（调 `0x103d518a0`，该处本身是 FUNC_REPL 区 0x103d51820..+1624 —— 即"把虚方法派发整体换成显式调用"）。
  5. **立即数改动**：`0x1033d08a0: mov w1,#0x39ad → #0x8132`；`0x1052e8e8d: mov w11,#0x36 → #6`。
  6. **条件分支摘除**：`0x10068e878` 附近 100B 内多处 `cbz/cbnz` → `nop`。
  7. **原地字符串替换**（31 个 ASCII 区，见 §5）。
- 另有一类"入口改成 `b` 跳进新段"的补丁，与 §3.2 的 456 条同源。

---

#### 5. 私服逻辑的交叉引用

##### 5.1 最硬的一条证据：`__cstring` 原地替换，长度刚好对齐
| VA | OLD | NEW |
|---|---|---|
| 0x105881811 | `https://skyeye.leiting.com/` | `http://@124.222.203.221:80/` |
| 0x1058817f0 附近 | `…green/pic/auditClientAsy\0https://skyeye.leiting.com/\0msg\0…` | `…green/pic/auditClientAsy\0http://@124.222.203.221:80/\0msg\0…` |

`skyeye.leiting.com` 是雷霆（leiting）的崩溃/日志上报域名。**把等长字符串原地覆盖，所有既有引用（ObjC/CFString 常量、`__DATA` 里的字面量指针）自动改指私服，无需改一行代码** —— 这解释了为什么 490 处 `124.222.203.221` 里绝大部分落在 `__cstring` 而没有对应的 `adrp+add` 补丁（我用向量化扫描 `adrp+add` 对：`__text` 内 68,453 对，命中私服串 VA 的 **0 条**；qword 指针命中 **0 条** → 引用是经 `adrp+ldr` 取 `__DATA`/CFString 结构里的指针，**具体引用点未逐个证实**）。
- 串计数（NEW，OLD 全为 0）：`124.222.203.221` **490**、`SP-ADMISSION` **34**、`client-admission` **51**、`player-auth` **72**、`/api/index.php` **41**（OLD 仅 1 处）。

##### 5.2 私服协议常量（全部来自 `__CNADMIT` 字符串池，与 `cn.admission.ClientAdmission` 同一 TU）
```
http://124.222.203.221/api/index.php
http://124.222.203.221/client-admission/challenge      http://124.222.203.221/client-admission/prove
http://124.222.203.221/client-admission/               http://124.222.203.221/player-auth/resume
http://124.222.203.221/player-auth/logout              http://124.222.203.221/player-auth/@9e5a0427f643227aaccb8a3f96b1e55dc845c5c069bd753f47a477eac225bd55
SP-ADMISSION-1   ios-184-admission-20260915   protocol / platform / handshake / challenge / nonce
x-sp-admission   X-SP-ADMISSION   sp_admission   client_admission   allowRetry   listener   job   tries
^CLIENT_|^RATE_LIMITED$         cn.account.PlayerLogin#pinball.context.remote.RequestState
"服务器校验响应无效，请稍后重试。"  "暂时无法连接服务器，请检查网络后重试。"  "当前客户端版本已停止支持，请到群聊下载新版安装包。"
```
含义推断（**置信度高**）：客户端启动时先走 `/client-admission/challenge` → `/client-admission/prove` 的挑战-应答，拿到 `SP-ADMISSION-1` 令牌，再带 `X-SP-ADMISSION` 头访问 `/player-auth/…` 与 `/api/index.php`；`ios-184-admission-20260915` 是"iOS 1.8.4 构建 2026-09-15"的准入协议版本串（与注入模块同名 `PlayerLogin.as`/`ClientAdmission.as` 呼应）。失败文案（版本停止支持/校验无效）说明**私服同时做了客户端版本闸门**。
同段另一片是**游戏配置表拷贝**：`http://000000000@124.222.203.221:80/wf_crash/crash.php`（原版 `wf_crash` 上报改指私服）、`https://www.taptap.com/app/218693/r…`、`1.0.19`、`CN`、`ReleaseCustom` 等（`xxx.xxx.xxx` 占位是原版脱敏）。

---

#### 6. 结论（可执行）

1. **15 段是什么**（置信度高）：一个**自研 mod/私服注入层**把「需要新增/替换的 Haxe(hxcpp) 代码 + 它们需要的 `__const` 数据分片 + 私服协议字符串 + 函数指针槽表」塞进 15 个新 `__SEGMENT`。其中
   - `__EQFIX`(49.5MB) 与 `__CNRECIO`(57MB) 是**注入代码的两大宿主**（202/171 个跳板落点，落点全是标准 hxcpp 函数）；
   - `__LENS`(9.2MB) 是**跳板表 + 数据**（尾部 7.4KB = 371 个 16B `adrp/add/br` 跳板）；
   - `__ABYAUTO/__CNUPDATE/__CNCACHE/__CNRECORD/__CNSHOP/__CNADMIT` 是**按功能模块切分**（深渊自动 / 更新 / 缓存 / 记录 / 商店 / 准入）的"代码头 + 数据 + 字符串池"；
   - 5 个 `__CN*TAB` 是**同一份 2.83MB 稀疏函数指针槽表的 5 份副本**（`__CNADTAB` 两份）；
   - `__HUDSTATE` 是**一个被整体搬迁的 HUD 函数**（含 double 常量池）。
2. **执行链**（置信度高）：改 `__TEXT` 函数入口 4 字节为 `b` → `__LENS` 尾部 16B 绝对跳板（或直接 `b`） → `__EQFIX`/`__CNRECIO` 里的注入函数；hook 体保存 x0–x7、重放被覆盖的序言、`b` 回原函数+4。`__mod_init_func`/LC_MAIN 均未改 → **纯静态内联 hook，不依赖 dyld 初始化**。chained-fixups 是否覆盖新段**未证实**（该二进制的 LC/fixup 区疑似被重写）。
3. **对写私服最有用的产出**（见 JSON）：
   - `dt_api.json`：49 个 `pinball.remote.*` 方法组 + 207 个叶子类型；
   - `dt_schema_structs.json`：4,825 条匿名结构 `{字段:类型}`（NEW 独有 222 条即新版本新增/改动字段）；
   - 私服协议常量与准入流程（§5.2）；
   - 5 个注入模块：`cn.startpoint.startup`、`cn.account.PlayerLogin`、`cn.admission.ClientAdmission`(+AdmissionSession)、`cn.ui.AbyssRecordDetails`(AbyssDetails)、`BattlePackSlicer`。
4. **生成工具判断**（置信度中）：**自研**——不像 Dobby/Substrate/Frida 的产物：(a) 跳板按距离在 `b` 与 `adrp/add/br` 间自动切换；(b) 用自定义段名做功能分模块（`__CNADMIT`/`__CNSHOP`… 与业务一一对应）；(c) 会整体搬迁函数并保留其常量池；(d) 用等长字符串原地替换改域名，靠既有引用生效；(e) 每个模块自带一份 2.8MB 指针槽表和 `__const` 数据副本（无去重，典型的"按模块打包"脚本行为）。整体像**一个人/一个团队为一款 Haxe 游戏定制的"段注入 + 入口 hook + 数据预置"框架**，而非通用加固/热更产品。
5. **未证实清单**：① `__CN*TAB` 的消费方（哪个函数读它、key 是什么）；② `__CNRECIO+0x18190f0`（`__HUDSTATE` 跳板目标）的功能；③ `0x100312230` 被禁用的具体功能；④ `0x1001122f0` 对应的 ObjC 方法名；⑤ chained fixups 对新段的覆盖；⑥ `__EQFIX` 中"代码 vs 数据"的精确比例（探针显示 94% 片段与 `__const` 相同，但其深部确有真代码）。


---
