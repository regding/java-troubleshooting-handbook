
[⬅️ 上一章](01-methodology-toolbox.md) · [📖 返回目录](README.md) · [➡️ 下一章](03-oom-scenarios.md)
# 02 · JVM 运行时内存区域

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. 线程私有：PC 寄存器、虚拟机栈、本地方法栈；线程共享：堆、方法区（JDK8+ 落地为元空间，使用本地内存）、运行时常量池、直接内存。
> 2. 对象优先在 Eden 分配（TLAB 无锁分配），大对象直入老年代（G1 是 humongous 区），经历一次 Minor GC 年龄+1，动态年龄判定可提前晋升。
> 3. 排查内存问题的第一性原理：先搞清「这次涨的是哪个区域」——堆看 jstat O/E 列、元空间看 M 列、堆外看 NMT 分类，区域判错方向就全错。
> 4. 容器环境里进程实际占用 RSS 由堆、元空间、线程栈、CodeCache、GC 开销、直接内存等**已触碰（committed 并实际驻留）**的部分构成，Xmx 只管其中一块；各上限（Xmx/Xss×N/MaxMetaspaceSize 等）是预留上限、未触碰页不计 RSS，按上限相加得到的是**上限估算**、会系统性高估。

---

### 2.1 运行时数据区总览

```mermaid
flowchart TD
    subgraph "线程共享"
        HEAP["堆 Heap<br/>对象实例与数组"]
        MPS["元空间 Metaspace<br/>类元数据(本地内存)"]
        CCS["压缩类空间<br/>Compressed Class Space"]
        CP["运行时常量池<br/>方法区一部分"]
        CC["代码缓存 CodeCache<br/>JIT编译后的本地代码"]
    end
    subgraph "线程私有"
        PC["程序计数器"]
        VS["虚拟机栈<br/>栈帧:局部变量表/操作数栈"]
        NLS["本地方法栈"]
    end
    subgraph "堆外扩展"
        DM["直接内存 DirectMemory<br/>NIO DirectByteBuffer"]
    end
    HEAP --> DM
```

| 区域 | 存什么 | 大小控制 | 溢出表现 |
|------|--------|---------|---------|
| 堆 | 对象实例 | `-Xms/-Xmx` | `OutOfMemoryError: Java heap space` |
| 元空间 | 类元数据（方法字节码信息等） | `-XX:MaxMetaspaceSize`（默认无限，受物理内存约束） | `OutOfMemoryError: Metaspace` |
| 压缩类空间 | 类的元数据指针部分（CompressedKlassPointer 专用） | `-XX:CompressedClassSpaceSize`（默认 1G） | `OutOfMemoryError: Compressed class space` |
| 虚拟机栈 | 栈帧（局部变量表/操作数栈） | `-Xss`（默认 512KB~1MB） | `StackOverflowError` / `OutOfMemoryError: unable to create new native thread` |
| 程序计数器 | 当前执行字节码行号 | 无需配置 | 唯一不会 OOM 的区域 |
| 代码缓存 | JIT 编译产物 | `-XX:ReservedCodeCacheSize`（默认 240MB~256MB） | 编译被关闭，性能骤降（无异常抛出！）|
| 直接内存 | DirectBuffer 数据 | `-XX:MaxDirectMemorySize`（默认≈-Xmx） | `OutOfMemoryError: Direct buffer memory` |

> **版本事实**：永久代在 JDK 8 被移除（JEP 122），类元数据移到本地内存的元空间——从此成为历史名词的是永久代与 `OutOfMemoryError: PermGen space`；`OutOfMemoryError: Metaspace` 是 JDK8+ 的现行错误（见 03 章），不是历史名词，但面试和旧资料仍常见。核实详情见 [13-附录](13-appendix-references.md)。

---

### 2.2 堆内分代结构

```mermaid
flowchart LR
    subgraph "堆 -Xmx"
        subgraph "新生代 -Xmn"
            EDEN["Eden 80%"] --> S0["From(S0) 10%"] --> S1["To(S1) 10%"]
        end
        subgraph "老年代"
            OLD["Old Gen"]
        end
    end
    EDEN -->|"MinorGC存活,年龄+1"| S0
    S0 <-->|"每轮Survivor间复制,年龄增长"| S1
    S1 -->|"年龄≥15或动态年龄判定"| OLD
    BIG["大对象"] -.->|"超过阈值直入老年代/humongous"| OLD
```

各代比例默认值**按收集器分列**（上图 8:1:1 与下表 NewRatio 是 Serial/Parallel 等静态分代口径，不是所有收集器的通用默认）：

| 参数 | 默认 | 说明 |
|------|------|------|
| NewRatio | 2（老年代:新生代=2:1） | Serial/Parallel 等静态分代、未设 -Xmn 时生效 |
| SurvivorRatio | 8 | Eden:S0:S1 = 8:1:1（静态分代口径） |
| G1 新生代占比 | 自适应，约 5%~60%（G1NewSizePercent/G1MaxNewSizePercent） | 未显式设 -Xmn/NewRatio 时由停顿目标动态调整，**不存在默认占堆 1/3**；显式设 -Xmn 会固定 young 区、基本禁用停顿目标控制 |
| MaxTenuringThreshold | 15（CMS 6，G1 15） | 年龄阈值上限 |
| TargetSurvivorRatio | 50 | 动态年龄判定依据 |

**动态年龄判定**：Survivor 中同龄及以下对象总和 > Survivor 一半，年龄 ≥ 该批对象年龄的直接晋升——这就是「明明没到 15 岁却进了老年代」的原因。排查 YGC 后晋升异常时必查此项。

---

### 2.3 对象的一生：分配 → 存活 → 回收

```mermaid
sequenceDiagram
    participant T as 应用线程
    participant E as Eden(TLAB)
    participant S as Survivor
    participant O as Old Gen
    T->>E: new Object() TLAB内BUMP指针分配
    Note over E: Eden满 → Minor GC(STW)
    E->>S: 存活对象复制到To区 年龄+1
    E->>O: 大对象/动态年龄达标者直通老年代
    Note over S: 每轮MinorGC在S0/S1间往复
    S->>O: 年龄达15(或动态判定)晋升
    Note over O: 老年代满 → Major/Full GC
    O-->>T: 回收后腾出空间 继续分配
```

TLAB（Thread Local Allocation Buffer）：每个线程在 Eden 里预租一小块私有空间，分配时只做指针碰撞（bump-the-pointer），无锁；TLAB 用尽再申请新 TLAB 或走慢速路径。JFR 里「Allocation outside TLAB」事件多 = 分配热点或大对象绕过 TLAB。

**对象一定在堆上吗？** 标量替换（逃逸分析开启时）可将未逃逸的小对象拆解为局部变量直接栈上消化，不产生堆分配；但这属于 JIT 优化行为，不是「栈上分配对象」的通用机制，不能依赖它解决内存压力。

---

### 2.4 内存水位怎么读

生产监控建议盯这几个水位（Prometheus + JMX Exporter 示例指标）：

| 指标 | 正常区间 | 异常信号 |
|------|---------|---------|
| 老年代占用（jstat O 列） | FGC 后应显著回落至 <60% | FGC 后不落或持续爬升 |
| Eden 使用速率 | 平稳锯齿 | 锯齿变陡=分配率突增 |
| 元空间 M 列 | 加载稳定后平稳 | 持续上涨不封顶 |
| CodeCache 使用 | 平稳 | 满 → JIT 全面停摆（无报错！性能悬崖） |
| 直接内存 | 平稳 | 与业务量同步持续涨 |

**RSS 构成公式**（容器排障必备；注意区分 reserved 与 committed）：

```text
RSS ≈ 已驻留的堆 + 元空间(committed 已触碰部分) + CodeCache(已用) + 线程栈(已触碰页)
     + DirectBuffers + GC工作内存(G1/ZGC) + Symbols + 其他native
上限估算 ≈ Xmx + MaxMetaspaceSize + ReservedCodeCacheSize + Xss × 线程数 + MaxDirectMemorySize + ...
# 上限估算把 reserved 当 RSS、未触碰页不计入,会系统性高估;实测用 smaps_rollup 的 Pss/Rss
```

案例：4G limit 的 pod，配 Xmx3g + 200 个线程 + Netty 直接内存，堆没满却被 OOMKilled —— 因为 3g 堆只是上限，加上元空间 ~150M + code cache 240M + 线程栈 200M + direct buffer 数百 M + GC 本地开销，RSS 轻松破 4G。详见 [10 章](10-offheap-container.md)。

---

### 2.5 区域判断实战：一次「内存高」的三向分流

线上说「内存高」，第一步永远是分流到具体区域：

```mermaid
flowchart TD
    S["告警:内存使用率高/RSS高"] --> Q1{"哪个区域?"}
    Q1 -->|"堆内"| Q2{"FGC后回落吗"}
    Q2 -->|"回落正常"| H1["看分配速率→06章"]
    Q2 -->|"不回落"| H2["泄漏嫌疑→04章"]
    Q1 -->|"元空间"| H3["类加载问题→09章"]
    Q1 -->|"堆外direct"| H4["NIO/Netty→10章"]
    Q1 -->|"RSS整体超预期"| H5["按RSS构成公式逐项核对<br/>NMT summary→01章/10章"]
```

命令对应关系：

```bash
# 堆内各代瞬时值
jcmd $PID GC.heap_info
# 元空间与压缩类空间
jstat -gcmetacapacity $PID   # 或 jstat -gcutil 看 M 列
# 全进程内存分布（⚠️ NMT 只能启动时开启 -XX:NativeMemoryTracking=summary,运行中补不了;开销为经验值约 5%~10% 量级、随分配强度变化,summary 档较低,需压测确认）
jcmd $PID VM.native_memory summary
# 进程真实占用（含全部native）
ps -o rss= -p $PID    # 单位 KB
cat /proc/$PID/smaps_rollup   # 更细：Rss/Pss/Private 各项
```

**NMT summary 输出速读**（重点行）：

```text
Total: committed=XXXX KB  reserved=XXXX KB      # JVM 视角的总量
- Java Heap (reserved=Xm, committed=Xm)          # 应≈Xmx
- Class (reserved=1112MB, #classes=N)            # 元空间+压缩类空间
- Thread (reserved=XXXMB #threads=N)             # 线程栈总量=Xss×N
- Code (reserved=XXXMB #segments=N)              # JIT 代码缓存
- GC (reserved=...)                              # GC 自身数据结构(G1大堆可达数百MB)
- Internal / Other / Symbol                      # Unsafe.allocateMemory: JDK8 记 Internal,JDK11+ 记 Other（JDK-8199752）
```

> 注意：NMT 不统计第三方 native 库（如压缩/图片库、Netty native epoll 等）的 malloc，所以 NMT Total 明显小于 RSS 时，缺口就在「非 JVM native 分配」里——用 pmap 排查（见 10 章）。

---

### 2.6 常见误区

| 误区 | 正确认知 |
|------|---------|
| 「Java 内存 = Xmx」 | Xmx 只是堆上限；RSS 还包括元空间/栈/codecache/direct/GC 开销 |
| 元空间还在堆里 | JDK8 起在本地内存，MaxMetaspaceSize 默认无上限（受 RSS 物理约束） |
| SurvivorRatio=8 所以 Eden 占堆 80% | 是新生代的 80%；新生代占比按收集器不同：静态分代 NewRatio=2 时约占堆 1/3，G1 未设 -Xmn 时自适应约 5%~60% |
| 对象总是分配在堆上 | TLAB 属于 Eden；逃逸分析+标量替换可让小对象不产生堆分配 |
| CodeCache 满了会 OOM | 不会抛异常，而是静默关闭 JIT 编译，表现为性能缓慢劣化 |
| 大对象必然进老年代 | PretenureSizeThreshold 只对 Serial/ParNew 有效（Parallel Scavenge 忽略它，默认 0）；G1 是 humongous 区块机制（≥Region/2），语义不同 |

---

## 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 JDK 8 为何元空间替永久代？** 类元数据入本地内存（JEP 122），摆脱 MaxPermSize 固定墙与堆 GC 耦合（§2.1、09 §9.2）。追问：类卸载条件不变（ClassLoader 不可达才卸），元空间有 high-water-mark 触发 FGC 机制。
- **Q2 对象多大？HashMap 100 万 entry 估算？** 压缩指针下对象头 12B、对齐 8B；逐项粗算 table≈16MB+Node≈32MB+Integer≈16MB+String/byte[]≈48MB，约 110~120MB 起、key 内容另加（§2.3）。追问：retained 计入仅经该对象可达的全部下游，支配节点深堆远大于浅堆（04 §4.4）。
- **Q3 有 TLAB 为何还有分配竞争？** 大对象超 TLAB 剩余/上限走 Eden 共享区 CAS 或直入老年代/humongous（§2.3）。追问：JFR outside TLAB 集中出现=大对象高频分配，用 allocation 采样定位调用栈。
- **Q4 栈帧里有什么？** 局部变量表、操作数栈、动态链接、返回地址；单帧大/递归深更快耗尽 -Xss（§2.1）。追问：StackOverflowError 是单线程栈深超限，unable to create new native thread 是 OS 资源耗尽，处理方向不同（03 §3.5）。
- **Q5 CodeCache 满了会怎样？** 不抛错，停编译退化解释执行、性能断崖（§2.1）。追问预防：保留分层编译、ReservedCodeCacheSize 给足（分层默认 240MB）、监控水位。
- **Q6 直接内存属运行时数据区吗？** 不属规范定义的数据区，受 MaxDirectMemorySize 约束、Cleaner 兜底回收（§2.1、10 章）；`ByteBuffer.clear()` 不释放 native 内存。追问：NIO 用它免堆内外拷贝，代价是生命周期自管。

---
## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 线程私有 vs 共享 | 私有：PC/虚拟机栈/本地方法栈；共享：堆/元空间/CodeCache/常量池 |
| 元空间位置 | JDK8 起在本地内存，不在堆；MaxMetaspaceSize 默认无上限 |
| 动态年龄判定 | Survivor 同龄总和>一半即提前晋升，YGC 晋升异常必查项 |
| TLAB | Eden 内线程私有序列，bump-pointer 无锁分配，大对象绕过 |
| RSS 公式 | 堆+元空间+栈×N+CodeCache+Direct+GC 开销+其他 native |
| NMT 盲区 | 不含第三方库 malloc；Total≪RSS 时缺口在非 JVM native |
| CodeCache 满 | 不报错、静默关编译、性能悬崖，监控水位而非等报错 |
| 区域分流 | 先判区域（堆/元/堆外）再进对应章节，方向错全错 |
| 逃逸分析 | 标量替换可消除小对象堆分配，是优化不是保证 |


## 本章出处

- Oracle《Java Virtual Machine Specification》运行时数据区章节（docs.oracle.com）
- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- [JEP 122](https://openjdk.org/jeps/122)（Metaspace）
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

[⬅️ 上一章](01-methodology-toolbox.md) · [📖 返回目录](README.md) · [➡️ 下一章](03-oom-scenarios.md)
