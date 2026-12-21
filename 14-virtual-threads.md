
[⬅️ 上一章](12-jvm-flags.md) · [📖 返回目录](README.md) · [➡️ 下一章](15-disk-io-fd.md)
# 14 · 虚拟线程排查：看不见的线程与 pinning

> 主讲版本：JDK 21/25（虚拟线程 JEP 444 于 JDK 21 转正；JDK 8/11/17 无虚拟线程，本章不适用。pinning 行为在 JDK 24 有分界，见 §14.3）；核实日期：2026-12-21
>
> 本章为 P3 追加章：编号接在附录 13 之后，但阅读顺序在附录之前（00–12 → 14 → 15 → 13 附录）。

> **📌 30 秒速览**
> 1. **jstack / `jcmd Thread.print` 只列平台线程**：未挂载（parked）的虚拟线程不在里面。服务用了虚拟线程还只看 jstack，等于对绝大多数请求线程盲视——这是本章第一坑。
> 2. 看虚拟线程用 **`jcmd $PID Thread.dump_to_file -format=json <文件>`**（JDK 21+）：按创建它的 executor/scope 分组列出全部虚拟线程。⚠️ JDK 21–24 的该 dump 不含锁/monitor 归属，查死锁仍要同时抓 `Thread.print -l`；JDK 25 起 dump 补了锁信息（可单份判读锁竞争），但仍不打印死锁信息（JDK-8356870），死锁判定仍需 `Thread.print -l`。
> 3. **pinning（钉住）**：虚拟线程阻塞却不能从 carrier（载体平台线程）上卸载，carrier 被白占。JDK 21–23 在 `synchronized` 内阻塞会 pin；**JEP 491 在 JDK 24 修复**，24+ 只剩 native 帧等少数场景。
> 4. pinning 检测靠 **JFR 事件 `jdk.VirtualThreadPinned`**（JDK 21+，默认启用、阈值 20ms）；`-Djdk.tracePinnedThreads` 只在 JDK 21–23 有效，JDK 24 已移除，写进新版启动脚本是死配置。
> 5. 虚拟线程把瓶颈从「线程数」转移到**下游资源**：连接池、限流、文件描述符（15 章）。线程不要钱之后，无界并发会把连接池和下游先打爆。
> 6. 假死排查顺序不变（止血→抓现场→分流），但现场要**双份抓**：传统 dump 看 carrier 与锁，JSON dump 看虚拟线程全貌。

---

### 14.1 背景原理：carrier、挂载与卸载

虚拟线程是 JDK 调度的轻量线程（JEP 444，JDK 21 转正），不是 OS 线程。它的栈帧在堆上以 continuation 形式保存；真正执行时**挂载（mount）**到一个平台线程上，这个平台线程叫 **carrier**；阻塞等待（IO、sleep、park 等）时**卸载（unmount）**，carrier 转去跑别的虚拟线程。

```mermaid
flowchart LR
    subgraph VT["虚拟线程(可达数万~百万,栈在堆上)"]
        V1["请求A 阻塞等DB"] 
        V2["请求B 可运行"]
        V3["请求C 阻塞等HTTP"]
    end
    subgraph CP["carrier 池(ForkJoinPool,默认并行度=可用核数)"]
        C1["carrier-1"]
        C2["carrier-2"]
    end
    V2 -->|"挂载执行"| C1
    V1 -.->|"卸载,不占carrier"| CP
    V3 -.->|"卸载,不占carrier"| CP
```

三个推论直接决定排查姿势：

- **平台线程数 ≈ 核数**，与请求并发数脱钩。`top -Hp` 看到的忙线程是 carrier，栈顶是「此刻恰好挂载的那个虚拟线程」的帧——拿 carrier 栈当请求栈读，会张冠李戴。
- **阻塞不再昂贵，但阻塞点照样是瓶颈**：等连接池、等下游、等锁的虚拟线程不烧 CPU，却堆积在堆上占内存、占连接与 fd。
- **carrier 是共享资源**：少数虚拟线程若 pin 住或长时间占用全部 carrier，其余虚拟线程连被调度的机会都没有，表现为「CPU 不高、请求全卡」。

调度器参数（启动时系统属性，改后需重启；一般不要调，先定位 pinning/阻塞点）：

| 属性 | 含义 | 默认 |
|------|------|------|
| `jdk.virtualThreadScheduler.parallelism` | carrier 池并行度 | 可用处理器数 |
| `jdk.virtualThreadScheduler.maxPoolSize` | carrier 池上限 | max(并行度, 256) |
| `jdk.virtualThreadScheduler.minRunnable` | 最少可运行 carrier 数 | max(并行度/2, 1)（向下取整） |

⚠️ 调大 parallelism 只是抬高 pinning 的天花板、延迟 carrier 耗尽，不修复 pinning 本身；且 carrier 变多会放大对下游的并发冲击。

---

### 14.2 症状识别：什么时候怀疑虚拟线程层

| 症状 | 与虚拟线程的关系 | 先看 |
|------|------------------|------|
| jstack 线程很少（几十个）但请求大量超时 | 请求都在虚拟线程里，jstack 看不见 | §14.3 JSON dump |
| CPU 不高、load 不高，吞吐却上不去 | carrier 被 pin/被长阻塞占满，或全卡在连接池 acquire | §14.3、§14.4 |
| 升级 JDK 21 启用虚拟线程后，某些接口反而变慢/假死 | synchronized pinning（21–23）或下游无界并发 | §14.4、§14.6 |
| 堆内存随并发涨、GC 压力大 | 海量虚拟线程的栈帧 + ThreadLocal 大对象驻留堆上 | §14.5 |
| 线程数告警消失但连接池/fd 告警来了 | 瓶颈转移到下游资源（预期内） | §14.6、15 章 |

误判排除：先按 00 章分流排除 GC 停顿（06 章）、容器 throttling（10 章）、下游本身故障；虚拟线程层问题的前提是「进程活着、carrier 不忙、请求不推进」。

---

### 14.3 定位手段（一）：抓到虚拟线程现场

```bash
# ① 确认版本与是否在用虚拟线程(JDK 21+ 才有虚拟线程;8/11/17 本章不适用)
jcmd $PID VM.version
# ② 传统 dump:看 carrier 与锁(⚠️ 只列平台线程,parked 的虚拟线程不在内;
#    JDK 24+ 会在 carrier 下附带其当前挂载虚拟线程的栈,但未挂载的仍看不到)
jcmd $PID Thread.print -l > /tmp/thread-print.txt
# ③ 虚拟线程全貌(JDK 21+;文件已存在会失败,加 -overwrite;先 df -h 确认落盘空间,
#    虚拟线程数十万时 JSON 可达百 MB 级;dump 含业务栈,传输/留存走合规通道)
jcmd $PID Thread.dump_to_file -format=json -overwrite /tmp/vthreads.json
#    纯文本版(人读友好,同样含虚拟线程):
jcmd $PID Thread.dump_to_file -overwrite /tmp/vthreads.txt
# ④ 三连拍:间隔 5 秒连抓 3 份 JSON,看同一批虚拟线程是否纹丝不动(与 08 章三连拍同理)
for i in 1 2 3; do jcmd $PID Thread.dump_to_file -format=json -overwrite /tmp/vt-$i.json; sleep 5; done
```

判读要点：

- JSON 按 **thread container**（创建虚拟线程的 executor / StructuredTaskScope）分组。先看哪一组数量异常膨胀——那通常就是失控的入口（如每请求新建虚拟线程去调慢下游、无超时）。
- 按栈顶帧归类统计：大量停在同一 `socketRead` / 连接池 `acquire` / `park` 帧 = 共同等待目标，与 08 章「按栈顶分流」同一套读法，只是样本从几百平台线程变成几万虚拟线程，**必须用脚本聚合，不要肉眼翻**（jq 按 container 计数、按栈顶帧计数即可；具体字段随 JDK 版本演进，解析前先看一份样本结构）。
- ⚠️ **JDK 21–24 的 dump_to_file 不含锁信息**：看到大量虚拟线程 BLOCKED 却查不到 monitor 归属时，回 ② 的 `Thread.print -l` 看 carrier 侧锁；JDK 25 起该 dump 含状态与锁信息，可单份判读锁竞争；但仍不打印死锁信息（JDK-8356870），死锁判定仍需 `Thread.print -l`。抓现场时把 JDK 版本与 dump 一起存档。
- 三连拍对比：数量持续增长且栈顶不变 = 下游/资源耗尽型堆积；数量稳定但个别虚拟线程长期同栈 = 单点死等（无超时调用、等永不到来的通知）。

---

### 14.4 定位手段（二）：pinning 检测

**pinning 是什么**：虚拟线程阻塞时本应卸载，但某些场景下 JVM 无法把它的栈从 carrier 上摘下来，carrier 被钉住陪等。carrier 数量只有核数量级，几个 pin 就能让整个调度器停摆——症状是 CPU 不高、吞吐塌陷、JSON dump 里大量虚拟线程无栈/未被调度。

**版本分界（最重要的一张表）**：

| 场景 | JDK 21–23 | JDK 24+（JEP 491） |
|------|-----------|---------------------|
| 在 `synchronized` 方法/块内阻塞、`Object.wait()`、等 monitor | **pin** | 不 pin，可卸载 |
| native 方法 / FFM 下行调用中回调 Java 并阻塞 | pin | 仍 pin |
| 类加载/类初始化期间阻塞 | pin | 仍 pin（少数） |
| 普通阻塞 IO（Socket/文件流）、`Thread.sleep`、`ReentrantLock`、BlockingQueue | 不 pin | 不 pin |
| `-Djdk.tracePinnedThreads=full/short` | 打印 pinning 栈（标注 `monitors:N` 的帧为元凶） | **已移除**，设置无效果 |

检测命令：

```bash
# JFR 事件法(JDK 21+ 通用;事件默认启用、阈值 20ms,短 pin 不记录)
# ⚠️ 录制有开销(通常低),先限时长;文件落持久卷,勿写满磁盘(15 章)
jcmd $PID JFR.start name=pinning settings=default duration=120s filename=/tmp/pinning.jfr
# 等录制结束(或 jcmd $PID JFR.stop name=pinning)后:
jfr print --events jdk.VirtualThreadPinned /tmp/pinning.jfr
# JDK 21-23 临时定位(需重启加参数;⚠️ 栈在关键代码执行中打印,高频 pin 时输出洪水,仅限短时排查):
#   java -Djdk.tracePinnedThreads=full -jar app.jar
```

判读：事件里看 pin 的持续时长、栈中持 monitor 的帧（21–23）或 native 帧（24+ 的 `pinnedReason`/carrier 信息）。偶发短 pin 无害；**同一帧高频/长时 pin 且 carrier 数被占满**才是事故。

修复路径（按优先级）：

1. **升 JDK 24+（生产建议直接 25 LTS）**：synchronized pinning 整类消失，无需改代码；为 pinning 把 synchronized 改 ReentrantLock 的旧改造不必改回，按语义选锁即可。
2. JDK 21–23 无法升级时：把 pin 帧处的 `synchronized` 换 `ReentrantLock`（阻塞时可卸载），或缩小临界区、把阻塞 IO 移出临界区；第三方库内部 synchronized 只能靠升级库/JDK。
3. native 帧 pin（JNI/FFM）：阻塞调用不要放在虚拟线程上跑，隔离到专用平台线程池执行（见 §14.6 的隔离原则）。

---

### 14.5 ThreadLocal 与虚拟线程

虚拟线程**支持** ThreadLocal，但语义成本变了：平台线程时代 ThreadLocal 条目数 ≈ 线程数（几百）；虚拟线程时代条目数 ≈ 并发请求数（几万起），每个条目驻留在堆上随虚拟线程存活。

- 症状：启用虚拟线程后堆占用/晋升量随并发线性涨，dump 里大量同类 ThreadLocal 值对象。定位走 04 章 MAT 支配树，按 ThreadLocal 值类型聚合。
- 原则：**不要用 ThreadLocal 在虚拟线程间传大对象/缓存**；请求上下文传递优先显式参数，或 JDK 25 已转正的 ScopedValue（JEP 506，只读、作用域绑定、用完即失效，天然适配虚拟线程）。JDK 21–24 的 ScopedValue 为预览 API，生产使用需 `--enable-preview` 并接受 API 变更风险，一般不建议在 21 上押注。
- 框架若内部用 ThreadLocal 存上下文（如安全上下文、MDC），虚拟线程下要核对框架的传播方式与清理是否完备；虚拟线程不池化复用，「忘记 remove 串话」的风险形态与平台线程池不同，但泄漏条目会随虚拟线程生命周期堆积。

---

### 14.6 连接池、限流与虚拟线程的配合

虚拟线程取消了「线程池大小 = 并发上限」这道天然闸门，闸门必须显式补回来：

| 资源 | 虚拟线程下的正确姿势 | 事故形态 |
|------|------------------------|----------|
| DB 连接池 | 池大小仍按 DB 承受力定（与虚拟线程数无关）；acquire 必须有超时，快速失败优于无限排队 | 数万虚拟线程 park 在 acquire 上，RT 全面塌陷且看似「线程不忙」 |
| 下游 HTTP/RPC | 信号量/限流器显式限并发 + connect/read 超时（08 章外呼铁律不变） | 无界并发打爆下游，雪崩回传 |
| CPU 密集任务 | 不要放虚拟线程（不释放 carrier，等于占核）；隔离到平台线程池 | carrier 被计算占满，IO 型虚拟线程饿死 |
| native/阻塞文件 IO 等 pin 场景 | 隔离到专用平台线程池 | pin 占满 carrier（§14.4） |
| 入口并发 | 网关/服务端仍要限流与背压，虚拟线程不等于无限接单 | 堆/fd/连接被堆积请求吃光（15 章） |

排查时看到「JSON dump 里虚拟线程海量 park 在同一 acquire 帧」，结论不是加虚拟线程或加 carrier，而是：查池大小与 DB 慢 SQL（08 §8.6）、查 acquire 超时配置、查入口是否缺限流。

---

### 14.7 假死排查流程（虚拟线程版）

```mermaid
flowchart TD
    S["请求全卡/吞吐塌陷<br/>进程活着"] --> Q1{"CPU 高吗"}
    Q1 -->|"高"| H1["先走 07 章 CPU 路径<br/>(含 GC 线程嫌疑)"]
    Q1 -->|"不高"| D1["双份抓现场:Thread.print -l<br/>+ dump_to_file JSON 三连拍"]
    D1 --> Q2{"虚拟线程都 park 在哪"}
    Q2 -->|"连接池 acquire"| H2["§14.6:池/慢SQL/超时/限流"]
    Q2 -->|"下游 socketRead"| H3["下游故障或无超时<br/>08 章外呼铁律"]
    Q2 -->|"大量无栈/未调度<br/>carrier 全忙"| Q3{"JFR 有 VirtualThreadPinned"}
    Q3 -->|"有,同帧高频"| H4["§14.4 pinning 修复<br/>21-23 优先升 JDK"]
    Q3 -->|"无"| H5["carrier 被 CPU 任务占满<br/>隔离计算型任务"]
    Q2 -->|"BLOCKED 在 monitor"| H6["锁竞争:21-24 结合 Thread.print -l<br/>25 看 JSON 锁信息;08 §8.5"]
```

止血顺序不变：摘流量/限流先行，现场双份抓完再重启；重启前确认 JSON dump 已落盘——虚拟线程现场重启即灭失，事后无从复盘。

---

### 14.8 carrier 饥饿的确认与监控

carrier 饥饿（starvation）指可运行的虚拟线程排队等 carrier，而 carrier 全被 pin 或长任务占住。它与「虚拟线程都在等下游」的区别在于：后者 carrier 空闲、前者 carrier 全忙但吞吐为零。

确认三步：

1. **看 carrier 栈**：`Thread.print -l` 里 carrier 线程（`ForkJoinPool-1-worker-*` 一类命名，属 CarrierThreads 组）栈顶若大面积停在同一 synchronized/native 帧，或同一 CPU 型业务帧，即占用源。
2. **对 JSON dump**：虚拟线程总数远超 carrier 数、且大量虚拟线程无栈帧/未挂载（还没被调度过），同时请求 RT 塌陷——排队发生在调度层，不是下游层。
3. **查 pinning 事件**：JFR `jdk.VirtualThreadPinned` 同帧高频出现即实锤（§14.4）；无 pinning 事件而 carrier 全在算，则是 CPU 型任务混入（§14.6 隔离）。

⚠️ 不要用「虚拟线程总数」做容量告警：虚拟线程便宜，总数大本身不是问题；要监控的是**排队时长与下游资源水位**——连接池 acquire 等待数/时长、下游 RT 与错误率、fd 用量（15 章）、堆上虚拟线程栈帧总量。入口侧保留并发上限（信号量/限流），让过载以快速失败而不是无限堆积的形式暴露。

上线虚拟线程前的检查单（排查视角）：

- JDK 版本：21–23 先评估 synchronized pinning 面（框架/驱动内部锁），能升 25 LTS 就升；
- 全部外呼有 connect/read 超时，连接池 acquire 有超时；
- CPU 密集与 native 阻塞已隔离到平台线程池；
- ThreadLocal 大对象已清理，上下文传递方式已核对；
- fd 上限、连接池、限流阈值按新并发量级重估（15 §15.4）；
- 抓现场脚本已更新为双份 dump（§14.3），值班手册同步。

---

## 常见误区

| 误区 | 正确认知 |
|------|----------|
| jstack 没几个线程 = 服务没在处理请求 | parked 虚拟线程不在传统 dump 里，用 dump_to_file JSON（§14.3） |
| top -Hp 的忙线程栈就是慢请求栈 | 那是 carrier，栈顶是恰好挂载的虚拟线程帧，不能对号入座 |
| 虚拟线程多了就加 carrier 并行度 | 只抬高 pinning 天花板；先定位 pin/阻塞点（§14.1、§14.4） |
| synchronized 在虚拟线程下永远有害 | JDK 24+ JEP 491 后不再 pin；21–23 才需换锁或升级 |
| tracePinnedThreads 能长期开着监控 | 21–23 仅短时排查（输出洪水）；24+ 已移除，用 JFR 事件 |
| 线程不要钱了，连接池也可以放大 | 池大小由 DB 承受力决定；并发闸门要靠限流/信号量显式补（§14.6） |
| ThreadLocal 随便用，反正线程不复用 | 条目数随并发请求数涨，堆上驻留；上下文传递用参数/ScopedValue（§14.5） |
| CPU 密集任务也丢虚拟线程 | 不释放 carrier，饿死 IO 型虚拟线程；隔离到平台线程池 |

---

## 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 虚拟线程假死，jstack 为什么看不见？** 传统 dump 只列平台线程，parked 虚拟线程不在内；用 `Thread.dump_to_file -format=json`（JDK 21+）按 container 分组看全貌（§14.3）。追问锁归属：21–24 该 dump 无锁信息，需配 `Thread.print -l`；25 起含锁信息可判锁竞争，但死锁信息仍不打印（JDK-8356870），死锁仍需 `Thread.print -l`。
- **Q2 什么是 pinning，版本分界？** 阻塞不能卸载、carrier 被钉住；21–23 synchronized 内阻塞 pin，JEP 491 在 JDK 24 修复，24+ 只剩 native 帧等（§14.4）。追问检测：JFR `jdk.VirtualThreadPinned`（默认启用、20ms 阈值）；tracePinnedThreads 24 已移除。
- **Q3 carrier 饥饿怎么判、怎么治？** CPU 不高吞吐塌、JSON dump 大量虚拟线程未调度；查 pinning 与 CPU 型任务占用，隔离后者、升级/换锁治前者，加并行度只是拖延（§14.1、§14.7）。
- **Q4 虚拟线程下连接池怎么配？** 池大小按 DB 承受力、acquire 带超时、入口限流显式补闸门；海量 park 在 acquire 是资源耗尽不是线程不够（§14.6）。
- **Q5 ThreadLocal 在虚拟线程下的坑？** 条目随并发数驻留堆上；大对象/缓存别走 ThreadLocal，上下文用显式参数或 ScopedValue（JDK 25 转正，§14.5）。

---

## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| dump 分界 | jstack/Thread.print 只列平台线程；虚拟线程用 dump_to_file JSON（JDK 21+） |
| 锁信息版本差 | dump_to_file 21–24 无锁归属需配 Thread.print -l；25 起含锁信息判锁竞争，死锁仍需 Thread.print -l（JDK-8356870） |
| carrier | 执行虚拟线程的平台线程，池默认并行度=核数；top 看到的是 carrier 不是请求 |
| pinning 定义 | 阻塞不能卸载、carrier 被钉住；少数 pin 即可停摆调度器 |
| pinning 版本线 | 21–23 synchronized pin；JEP 491 于 JDK 24 修复；24+ 只剩 native 帧等 |
| pinning 检测 | JFR jdk.VirtualThreadPinned（默认启用/20ms 阈值）；tracePinnedThreads 24 已移除 |
| 调度器参数 | parallelism/maxPoolSize/minRunnable 启动时属性；调大不治 pinning |
| ThreadLocal | 条目数随并发涨、驻留堆上；上下文传递用参数/ScopedValue（25 转正） |
| 并发闸门 | 线程池闸门消失后，连接池超时+限流/信号量必须显式补 |
| 任务隔离 | CPU 密集与 native 阻塞隔离到平台线程池，别占 carrier |
| 假死现场 | 双份抓（Thread.print -l + JSON 三连拍）再重启，虚拟线程现场重启即灭失 |

---

## 本章出处

- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)（JDK 21 转正；传统 thread dump 不含虚拟线程、dump_to_file 的设计说明）
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)（JDK 24；tracePinnedThreads 移除、VirtualThreadPinned 事件保留与增强）
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506)（JDK 25 转正）
- Oracle《Java Platform, Standard Edition Tools Reference》jcmd 章节（Thread.dump_to_file 选项与版本适用范围，docs.oracle.com）
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

[⬅️ 上一章](12-jvm-flags.md) · [📖 返回目录](README.md) · [➡️ 下一章](15-disk-io-fd.md)
