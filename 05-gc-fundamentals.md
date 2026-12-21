
[⬅️ 上一章](04-memory-leak.md) · [📖 返回目录](README.md) · [➡️ 下一章](06-gc-tuning.md)
# 05 · GC 基础原理与收集器演进

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. 所有 GC 的核心是三件事：**怎么找到垃圾**（可达性分析）、**怎么回收空间**（复制/标记-清除/标记-整理）、**怎么让世界停下**（安全点/Safepoint）。
> 2. 三色标记是并发标记的理论底座；漏标的两个条件由「增量更新」（CMS 写屏障、ZGC 读屏障式增量更新）与「原始快照 SATB」（G1/Shenandoah）分别堵住。
> 3. 收集器演进主线 = **停顿越来越短、堆越来越大、并发化程度越来越高**：Serial → Parallel（吞吐优先）→ CMS（低停顿先行者，JDK9 弃用 JEP 291、JDK14 移除 JEP 363）→ G1（JDK9 起默认，版本事实见 [13 章附录](13-appendix-references.md)）→ ZGC/Shenandoah（亚毫秒停顿，ZGC 分代模式 JDK21 落地 JEP 439）。
> 4. 选型不是越新越好：吞吐型批处理 Parallel 依然能打；通用服务 G1 是默认答案；超大堆+极致尾延迟才上 ZGC。核实时间线见 [13-附录](13-appendix-references.md)。

---

### 5.1 垃圾判定：引用计数 vs 可达性分析

| 方案 | 原理 | 缺陷 | 采用者 |
|------|------|------|--------|
| 引用计数 | 对象被引用数+1，失效-1，0 即垃圾 | 循环引用无法回收；计数维护开销 | CPython（辅以分代）、COM |
| 可达性分析 | 从 GC Roots 出发遍历对象图 | 需要 STW 一致性快照（或并发协议） | HotSpot 及主流 JVM |

GC Roots 清单：虚拟机栈局部变量表引用的对象、方法区静态字段与常量引用、JNI 全局引用、活跃线程本身、同步锁持有的对象、JMXBean 等。

四种引用强度与回收时机：

| 引用 | 回收时机 | 典型用途 | 类 |
|------|---------|---------|-----|
| 强 | 永不（可达时） | 普通变量 | - |
| 软 SoftReference | 内存不足时 | 缓存 | `SoftReference` |
| 弱 WeakReference | 下次 GC 必收 | ThreadLocalMap key、WeakHashMap | `WeakReference` |
| 虚 PhantomReference | 随时可收，仅用于通知 | 堆外内存释放回调（Cleaner 底座） | `PhantomReference` |

---

### 5.2 三色标记与并发标记的两个问题

```mermaid
flowchart TD
    subgraph "三色抽象"
        W["白色:未访问<br/>扫描结束仍白=垃圾"]
        G["灰色:自身已扫<br/>成员未扫完"]
        B["黑色:自身+成员全扫<br/>确认存活"]
    end
    W -->|"被访问"| G -->|"成员扫完"| B
```

**并发标记的核心矛盾**：用户线程与 GC 线程同时改引用，可能把「黑→白」直接相连且「灰→白」路径断开，导致白色对象被误杀——即**浮动垃圾**（多标，可容忍，下轮再收）与**对象消失**（漏标，致命）。

漏标同时满足两个条件：
1. 赋值器插入了一条或多条**黑到白**的新引用；
2. 赋值器删除了全部**灰到白**的直接或间接引用。

两大流派各堵一个条件：

| 方案 | 堵哪个条件 | 实现 | 使用者 |
|------|-----------|------|--------|
| 增量更新 Incremental Update | 条件1（黑挂新白→把黑变灰重扫） | 写屏障记录新增引用 | CMS |
| 原始快照 SATB | 条件2（灰断旧白→按快照当活处理） | 写屏障记录删除引用 | G1、Shenandoah |

SATB 产生浮动垃圾但标记更快（一次搞定）；增量更新需 rescan 黑色节点，CMS 最终标记耗时波动大——这是 G1 替代 CMS 的理论优势之一。

**写屏障**：在引用赋值前后插入的 AOP 式小段代码（类似拦截器），把变更记入队列供并发标记修正。它是并发标记正确性的执行机制，也是 G1 维护 Remembered Set 的手段。

---

### 5.3 安全点与安全区域

STW 操作（Young GC、Final Mark、偏向锁撤销等）必须等所有用户线程跑到安全点（Safepoint）才能开始。安全点是指令流中特定位置（方法调用、循环回跳、异常跳转），保证此处寄存器/栈帧的引用信息可被准确枚举。

```mermaid
sequenceDiagram
    participant GC as GC线程
    participant T1 as 用户线程A
    participant T2 as 用户线程B(大循环)
    GC->>T1: 请求Safepoint
    GC->>T2: 请求Safepoint
    T1->>GC: 很快到达,挂起等待
    Note over T2: 计数型大循环不回访安全点<br/>一直跑不到!
    T2-->>GC: 循环结束才到达
    Note over GC,T2: 全体等待B=长STW前奏<br/>表现为"无GC却卡顿"
```

排查线索：日志出现 `Reaching safepoint` 耗时高（JDK9+ `-Xlog:safepoint`；JDK8 的 `-XX:+PrintSafepointStatistics` 在 JDK11 废弃、后续移除，不要带进新 JDK 启动参数），但真正 GC 操作很短——就是有线程迟迟到不了安全点。JDK10 后引入循环分层数（loop strip mining）缓解计数循环问题。

**安全区域**是安全点的扩展：线程处于 Sleep/Blocked 时无法主动跑到安全点，用安全区域（一段引用关系不变的代码区间）登记后即可安心睡，醒来时检查是否度过了发起阶段。

---

### 5.4 经典收集器谱系

```mermaid
flowchart LR
    subgraph "新生代"
        SER["Serial<br/>单线程复制"] 
        PAR["ParNew<br/>Serial多线程版(CMS搭档)"]
        PSY["Parallel Scavenge<br/>吞吐优先"]
    end
    subgraph "老年代"
        SOC["Serial Old<br/>标记整理"]
        PCMS["CMS<br/>并发标记清除"]
        POC["Parallel Old"]
    end
    subgraph "整堆"
        G1["G1<br/>Region化,可预测停顿"]
        ZGC["ZGC<br/>着色指针,亚毫秒"]
        SH["Shenandoah<br/>转发指针,亚毫秒"]
    end
    SER --- SOC
    PAR ---|"配套"| PCMS
    PSY --- POC
```

| 收集器 | 算法 | 线程 | 目标 | 状态 |
|--------|------|------|------|------|
| Serial / Serial Old | 复制 / 标整理 | 单线程 | 简单高效 | 客户端/小内存仍在用 |
| ParNew | 复制 | 多线程 | 配合 CMS | JDK14 随 CMS 移除 |
| Parallel Scavenge / Old | 复制 / 标整理 | 多线程 | **吞吐量**最大 | 吞吐场景默认(JDK8 默认) |
| CMS | 标记-清除 | 并发 | **停顿**最短(当时) | JDK9 弃用→JDK14 移除 |
| G1 | Region 化标整(整体) | 并发 | 停顿可控可预测 | **JDK9+ 服务端默认** |
| ZGC | 着色指针+读屏障 | 并发(几乎全程) | 亚毫秒停顿 | JDK11 实验→15 生产→21 分代 |
| Shenandoah | 转发指针+读屏障 | 并发 | 亚毫秒停顿 | Red Hat 主导，OpenJDK 提供 |
| Epsilon | 无操作 | - | 实验基准/短命任务 | 不回收，跑完就退 |

**CMS 七阶段速记**（面试高频）：初始标记(STW,只标 Roots 直连) → 并发标记(与用户并发) → 并发预清理 Concurrent Preclean(处理并发期新脏卡) → 可中断预清理 Abortable Preclean(等年轻代回收划边界) → 重新标记(STW,修正并发期变动,增量更新) → 并发清除 → 并发重置。速记时可省两个预清理：初标→并发标→重标→并发清→并发重置。三个痛点：CPU 敏感（并发占核）、浮动垃圾（标记期间新垃圾只能下次）、**标记-清除碎片**（大对象放不下提前触发 Full GC）+ 并发失败退化为 Serial Old（concurrent mode failure）。

---

### 5.5 G1：Region 化与可预测停顿

G1 把堆切成 ~2048 个等大 Region（1~32MB，2 的幂），每个 Region 动态扮演 Eden/Survivor/Old/Humongous 角色，不再物理隔离各代：

```mermaid
flowchart TD
    subgraph "G1堆布局"
        R1["E"] --- R2["O"] --- R3["H(humongous)"] --- R4["E"] --- R5["S"] --- R6["O"] --- R7["空闲"] --- R8["H连续区块"]
    end
    RSET["每Region一张RSet<br/>谁引用了我(点入引用)"]
    CARD["Card Table 卡表<br/>我引用了谁(点出)"]
    RSET -.维护靠写屏障.-> R8
```

关键机制：
- **Humongous 判定**：对象 ≥ Region 一半即为 humongous，占用一个或多个连续 Region，逻辑上属老年代——**大对象泛滥会打乱 G1 的回收节奏与停顿预测**（06 章实战）；
- **RSet（Remembered Set）**：解决「老年代单独分区指向新生代」的点入引用，避免回收单区时全堆扫描；代价是写屏障维护开销与额外内存（大堆可达数百 MB）；
- **停顿预测模型**：统计每个 Region 回收成本（历史均值）。注意 CSet 构成：**Young GC 的 CSet 是全部年轻代 Region**（不挑）；**Mixed GC** 才在 `-XX:MaxGCPauseMillis`（默认 200ms）软目标预算内按收益挑部分老年代 Region 加入 CSet；
- **Mixed GC**：**老年代容量占用率**达 `InitiatingHeapOccupancyPercent`（IHOP，官方定义为老年代容量百分比，JDK8 旧文档「整堆」口径已过时；初始值 45，JDK9+ 默认自适应——依据并发标记耗时与老年代分配速率动态推算，非随停顿目标调）后启动并发周期，随后几轮 Young GC 顺带回收部分老年代 Region（即 Mixed GC）；
- **失败退化链**：并发标记跟不上分配 → `to-space exhausted` → Full GC（JDK10 起并行 Full GC，不再是单线程 Serial Old 兜底）——这是 G1 最需要避免的雪崩路径。基本类型数组等 humongous 对象在并发周期中可被 eager reclaim，并非一律等 Full GC。

---

### 5.6 ZGC 与 Shenandoah：亚毫秒时代

**ZGC 核心技术**：
- **着色指针（Colored Pointers）**：64 位指针中借几位存 GC 元数据（Marked0/Marked1/Remapped/Finalizable），GC 状态直接编码在指针里；
- **读屏障（Load Barrier）**：线程加载引用时检查指针颜色，发现过期则触发「自愈」——更新为最新地址后再返回。应用看到的永远是有效引用；
- **并发整理**：对象搬迁（Relocation）阶段用户线程几乎不停——因为读屏障自愈兜住了「搬到一半被读到」的情况；停顿只存在于根部扫描等极小窗口，与堆大小无关；
- **分代 ZGC（JEP 439, JDK21）**：非分代版本对短命对象也要全堆标记，浪费明显；分代后年轻代独立回收，吞吐损失大幅缩小。启用方式按版本：**JDK21 须 `-XX:+UseZGC -XX:+ZGenerational`**（只写 UseZGC 仍是非分代）；JDK23 起分代为默认（JEP 474）；JDK24 移除非分代形态（JEP 490，见 [13 章附录](13-appendix-references.md)）。

**Shenandoah 差异点**：不用着色指针（兼容更多平台），改用**转发信息 + 读引用屏障**实现并发整理——Shenandoah 1.0 用独立的 Brooks 转发指针（对象头前加一跳转槽）；JDK13 起的 Shenandoah 2.0（JDK-8225530）已把转发信息编码进 mark word，不再占额外转发字，估算内存开销别按 1.0 的独立槽算。OpenJDK 内置，Oracle JDK 不含。时间线：JEP 189（JDK12 实验）→ JEP 379（JDK15 转正）→ JEP 404（JDK24 分代实验）→ JEP 521（JDK25 分代转正但默认仍单代，分代需 `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`）。

**两者共同适用边界**：停顿 <1ms 且与堆解耦（TB 级堆同样亚毫秒）；代价是吞吐损失（历史上 10%~15%，分代 ZGC 后大幅改善）与更高 CPU/内存开销。中小堆、吞吐敏感服务留在 G1 通常更优。

---

### 5.7 选型决策

```mermaid
flowchart TD
    S["收集器选型"] --> Q1{"JDK版本"}
    Q1 -->|"8"| A1["Parallel(默认)或CMS(遗留)<br/>升级是根治"]
    Q1 -->|"11"| A2["G1(默认)为主<br/>大堆低延迟试ZGC"]
    Q1 -->|"17/21+"| A3["G1默认<br/>延迟敏感上ZGC(21开分代)"]
    A3 --> Q2{"业务特征"}
    Q2 -->|"批处理/离线计算"| B1["Parallel 吞吐最大化"]
    Q2 -->|"通用在线服务"| B2["G1 + 合理停顿目标"]
    Q2 -->|"超大堆/尾延迟敏感<br/>网关/交易核心"| B3["ZGC 分代模式"]
```

常见误区提示：MaxGCPauseMillis 设得过小（如 20ms）会让 G1 把新生代压得过小 → YGC 变得极频繁 → 总吞吐崩塌；参数调优见 06 章。

---

## 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 CMS 与 G1 区别、为何被取代？** 标记-清除碎片 vs Region 化整理、只管老年代 vs 整堆、无停顿预测 vs 预测模型（§5.4、§5.5）。追问 concurrent mode failure：并发回收赶不上填充退化 Serial Old FGC；⚠️ CMS 已于 JDK 14 移除，相关 flag 现代 JDK 写了起不来，仅 JDK 8 存量适用。
- **Q2 三色标记、SATB vs 增量更新？** 漏标需「黑挂白+灰断白」同现；增量更新破坏前者（CMS），SATB 破坏后者（G1/Shenandoah）（§5.2）。追问：SATB 重标记只处理删除记录、时长可控，代价是浮动垃圾。
- **Q3 安全点是什么、GC 正常却卡一下？** 全体线程到安全点 STW 才开始，Reaching Safepoint 长即卡顿（§5.3）。追问定位：`-Xlog:safepoint`（JDK9+）看分解+JFR Safepoint 事件对齐线程 dump；根治拆超长循环。
- **Q4 Humongous 为何是问题之源？** ≥Region 一半走连续 Region、属老年代、可能抢占并发标记、打碎 Region（§5.5）。追问 RegionSize：原则 Region > 2×最大常规对象（4MB 对象设 16M，设 8M 仍 humongous），2 的幂 1–32M、改后重启，一般保持自动。
- **Q5 ZGC 为何亚毫秒且与堆大小无关？** 着色指针+读屏障自愈+几乎全并发，STW 只剩根扫描（§5.6）。追问分代 ZGC：治非分代全堆标记吞吐损失，JDK21 须显式 `-XX:+ZGenerational`、23 起默认、24 移除非分代。
- **Q6 吞吐 vs 延迟怎么量化？** 从 SLA 反推停顿预算，批处理看总时长（§5.7）。追问 G1 基线：MaxGCPauseMillis=200 起步、Xms=Xmx、IHOP 保持自适应、开统一 GC 日志观察后再迭代。

---
## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 垃圾判定 | 可达性分析为准；强软弱虚四级引用决定回收时机 |
| 三色漏标条件 | 黑挂新白 + 灰断旧白同时发生才漏；两流派各堵其一 |
| SATB vs 增量更新 | G1/Shenandoah 用 SATB(快照)，CMS 用增量更新(重扫黑) |
| 安全点卡顿 | Reaching safepoint 长=有线程晚到，-Xlog:safepoint 定位 |
| CMS 七字诀 | 初标(STW)→并发标→预清理→可中断预清理→重标(STW)→并发清→并发重置；碎片+CMF 两死穴 |
| G1 核心 | Region 化+RSet 点入引用+停顿预测选 CSet+Mixed GC |
| Humongous | ≥Region/2 进特殊区，打乱节奏；治理靠切片/调 RegionSize |
| G1 雪崩链 | 并发慢于分配→to-space exhausted→Serial Old Full GC |
| ZGC 三支柱 | 着色指针+读屏障自愈+几乎全程并发；21 起分代成推荐 |
| 选型口诀 | 吞吐 Parallel、通用 G1、超大堆低延迟 ZGC；版本决定可选集 |


## 本章出处

- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- [JEP 189](https://openjdk.org/jeps/189)、[JEP 291](https://openjdk.org/jeps/291)、[JEP 363](https://openjdk.org/jeps/363)、[JEP 379](https://openjdk.org/jeps/379)、[JEP 404](https://openjdk.org/jeps/404)、[JEP 439](https://openjdk.org/jeps/439)、[JEP 474](https://openjdk.org/jeps/474)、[JEP 490](https://openjdk.org/jeps/490)、[JEP 521](https://openjdk.org/jeps/521)
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

[⬅️ 上一章](04-memory-leak.md) · [📖 返回目录](README.md) · [➡️ 下一章](06-gc-tuning.md)
