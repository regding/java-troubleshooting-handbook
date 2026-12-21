
[⬅️ 上一章](00-quick-index.md) · [📖 返回目录](README.md) · [➡️ 下一章](02-memory-regions.md)
# 01 · 排查方法论与工具箱

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. 生产排查四步法：**保现场 → 定症状 → 缩范围 → 验根因**；任何动作先想「会不会破坏现场」。
> 2. 止血优先于根因：摘流量、重启、回滚都是合法手段，但止血前必须留证据。
> 3. JDK 自带工具够覆盖 80% 场景：`jcmd` 是现代统一入口（jmap/jstack/jinfo 功能都并入），JFR 是低开销持续监控首选。
> 4. Arthas 解决「在线诊断不改代码」，async-profiler 解决「CPU/分配热点可视化」，MAT 解决「堆 dump 分析」——三者互补不互替。

---

### 1.1 排查四步法

```mermaid
flowchart LR
    A["① 保现场"] --> B["② 定症状"]
    B --> C["③ 缩范围"]
    C --> D["④ 验根因"]
    A2["堆dump/GC日志/jstack<br/>NMT/JFR"] -.-> A
    B2["五大类症状归类<br/>内存/GC/CPU/线程/环境"] -.-> B
    C2["线程→代码→依赖→环境<br/>逐层排除"] -.-> C
    D2["复现实验+修复后对比<br/>确认因果而非相关"] -.-> D
```

**① 保现场**：第一时间采集堆 dump（或确认 OOM 自动 dump 已配置）、GC 日志、线程 dump、NMT 数据。注意采集顺序：先抓无损的（日志、jstack），再抓有代价的（heap dump 会触发 Full GC）。

**② 定症状**：用 00 章路由表把问题归入五大类，避免上来就猜原因。同一进程可能多症并发（如 CPU 高 + FGC 频繁），要分辨主因和伴生现象——通常是内存问题引发 GC 风暴再引发 CPU 高，主因在内存。

**③ 缩范围**：沿「线程 → 代码 → 依赖 → 环境」四层往下钻：jstack 定位到线程状态 → 对应到代码行 → 检查其调用的下游（DB/缓存/RPC）→ 排除容器/OS 层因素。

**④ 验根因**：找到嫌疑点不算完，要做**验证闭环**：改参数/代码后观察指标恢复；能复现的做最小复现实验；不能复现的用排除法 + 多次同类故障印证。只修不验等于没修。

**止血优先原则**：生产第一目标是恢复服务，不是找真相。常见止血手段按破坏性排序：

| 手段 | 生效速度 | 现场损失 | 适用 |
|------|---------|---------|------|
| 摘流量（权重调 0/下线实例） | 秒级 | 无 | 单实例异常，集群健康 |
| 重启 | 分钟级 | 堆内数据丢失，dump 可保留 | 内存泄漏/假死 |
| 回滚版本 | 分钟级 | 无（配置外置时） | 发布后出现的问题 |
| 扩容稀释 | 分钟级 | 无 | 容量型问题 |
| 调参重启（如加堆） | 需重启 | 无 | 参数型根因 |

---

### 1.2 工具总览矩阵

| 工具 | 类型 | 典型场景 | 开销 | 是否需预装/预热 |
|------|------|---------|------|----------------|
| `jcmd` | JDK 自带 | 统一诊断入口（dump/flags/classhisto/NMT/JFR） | 低 | 否 |
| `jstat` | JDK 自带 | GC 统计连续采样 | 极低 | 否 |
| `jstack` / `jcmd Thread.print` | JDK 自带 | 线程现场快照 | 低 | 否 |
| `jmap -histo` | JDK 自带 | 对象直方图快速看谁占内存（attach 不稳时改用 jcmd GC.class_histogram） | 中（live 会 FGC） | 否 |
| JFR + JMC | JDK 自带(8u262+免费) | 持续低开销全维度记录 | ~1% | 否 |
| **Arthas** | Java Agent | 在线诊断：watch/trace/tt/热更新 | 中（watch 大流量方法慎用） | 需 attach，无需重启 |
| **MAT** | 离线分析 | 堆 dump 支配树/泄漏报告 | 离线 | 本机分析，不碰生产机 |
| **async-profiler** | native agent | CPU/分配/锁热点火焰图 | 低(~1-3%) | 需 attach |
| Grafana/Prometheus | 监控平台 | 趋势与告警（非定位） | 无 | 前置建设 |

选型口诀：**趋势看监控，现场用 jcmd/jstack，热点上 profiler，深挖开 MAT，动态追踪 Arthas**。

---

### 1.3 jcmd：现代统一诊断入口

`jps -l` 先拿 pid（容器内直接 `jcmd 1 ...` 或用 `pgrep java`）。核心子命令：

```bash
# —— 进程与 JVM 基本信息 ——
jcmd $PID VM.uptime                  # 运行时长
jcmd $PID VM.flags                   # 生效的 JVM 参数（排查"参数没生效"必看）
jcmd $PID VM.flags -all              # 全量最终参数值(含默认值,等价 java -XX:+PrintFlagsFinal -version)
jcmd $PID VM.command_line             # 启动命令行与 JVM 参数来源(jcmd 无 VM.command_line_flags 子命令)

# —— 内存 ——
jcmd $PID GC.heap_info               # 各代容量/占用（比 jstat 更准的瞬时值）
jcmd $PID GC.class_histogram         # 对象直方图（live 触发 FGC，慎用）
jcmd $PID GC.heap_dump /path/a.hprof # 堆 dump（同上，触发 FGC）
jcmd $PID VM.native_memory summary   # NMT 内存分类（需启动加 -XX:NativeMemoryTracking=summary）

# —— 线程 ——
jcmd $PID Thread.print -l            # 线程 dump（同 jstack -l,含 ownable synchronizers 与 j.u.c 锁属主）

# —— 类与编译 ——
jcmd $PID VM.metaspace               # 元空间 committed/used 绝对值（JDK 11+;JDK8 回退 jstat -gc 看 MC/MU）
jcmd $PID VM.classloader_stats       # 各 ClassLoader 类数/元空间占用（11+ 主用）
# GC.class_stats 仅 JDK 8-13 可用（14 弃用、15 移除,JDK-8235334/8232759;JDK8 需启动加
# -XX:+UnlockDiagnosticVMOptions,⚠️ 默认请求 Full GC 慎用）——11+ 不要再写进排查流程
jcmd $PID Compiler.CodeHeap_Analytics  # JIT code heap 分析(JDK11+;编译次数统计用 jstat -compiler)
jcmd $PID Compiler.codecache         # code cache 使用情况

# —— 性能采集 ——
jcmd $PID JFR.start name=rec duration=120s filename=/tmp/rec.jfr settings=profile
jcmd $PID JFR.dump name=rec filename=/tmp/snap.jfr
jcmd $PID JFR.stop name=rec
jcmd $PID PerfCounter.print          # 原始性能计数器
```

**易错点**：
- 容器内没有这些工具？宿主机 jdk 工具连容器进程会报 `attach` 失败——进容器执行，或用 kubectl debug（ephemeral container 共享进程命名空间）。
- jmap/jstack/jcmd 都是 JDK `bin/` 自带（非第三方独立工具），但须与目标进程**同一大版本**匹配：跨大版本 attach 会失败或输出异常，容器/旧版本机器上优先用其自带的同版本工具。
- `GC.class_histogram` 默认 live（触发 Full GC）；加 `-all` 可包含不可达对象、不触发 FGC（与 `GC.heap_dump -all` 对应，统计含垃圾）。`jmap -histo <pid>`（不带 :live）同理。
- `Thread.print -l` 与 `jstack -l` 输出一致（`-l` 才输出 Locked ownable synchronizers，ReentrantLock 持有者才可见）。进程 hang 死、jcmd 也挂时：JDK8 用 `jstack -F`，JDK9 起 `-F` 已移除——JDK9+ 改用 `jhsdb jstack --pid $PID`（core 用 `jhsdb jstack --exe <java> --core <core>`）或 `kill -3`。⚠️ `kill -3`（SIGQUIT）的 dump 输出到进程 stdout，容器里可能进日志系统或丢失，且 jstack 挂死时同样可能无输出；`jhsdb` 靠 ptrace 冻结目标进程，detach 异常可能使目标崩溃，非不得已不用。

---

### 1.4 jstat：GC 连续采样

```bash
jstat -gcutil $PID 1000 60     # 每 1s 采样一次，共 60 次
# 列含义: S0 S1 E O M CCS YGC YGCT FGC FGCT GCT
#  S0/S1 幸存者占用%, E Eden占用%, O 老年代占用%, M 元空间占用%
#  YGC/FGC 次数, YGCT/FGC/GCT 累计耗时(s)
jstat -gc $PID 1000 5          # 容量字节级明细(KB)
jstat -gccapacity $PID         # 各代容量演进
```

读数要点：
- **O 列高位 + FGC 次数持续增长且 O 不降** = 泄漏特征，转 04 章。
- **E 列锯齿陡峭** = 分配速率高，算一下：`(两次采样Eden差值)/时间 = 分配速率 MB/s`，转 06 章。
- **M 列持续攀升且 FGC 后 committed 不回落** = 元空间膨胀（M 列是 used/committed，单看百分比不作触顶判据，11+ 用 VM.metaspace 看绝对值），转 09 章。
- YGCT/YGC 得到平均单次 YGC 耗时，>50ms 就值得关注停顿预算。

---

### 1.5 JFR：低开销持续记录

JFR 从 JDK 11 起随 OpenJDK 完整开源（8u262 backport 到 8），开销 ~1%，可以**常驻开启**，是「出事后才发现没数据」的最佳保险。

```bash
# 启动参数常驻（推荐生产基线：default 档开销最低）
-XX:StartFlightRecording=disk=true,maxage=12h,maxsize=2g,\
name=prod-rec,dumponexit=true,settings=default
# 按需叠加：仅在怀疑泄漏排查时加 path-to-gc-roots=true（官方默认关闭，收集耗时大）
# 需要更高采样频率与更多事件时用 settings=profile（开销约 1%），可运行中动态叠加

# 或运行中动态开始
jcmd $PID JFR.start duration=10m filename=/tmp/hot.jfr settings=profile
```

事件类型速查：

| 排查目标 | 关键事件 |
|---------|---------|
| 分配热点 | Allocation outside TLAB / in new TLAB |
| 长停顿 | Java Monitor Blocked / Thread Park |
| GC 细节 | All GC events（各阶段耗时构成） |
| IO 慢 | Socket Read/Write, File Read/Write（含对端地址） |
| 安全点 | Safepoint synchronization（长 WaitCount） |
| 方法采样 | ExecutionSample → 火焰图（JMC 或 spark 用它渲染） |

分析工具：JDK Mission Control (JMC) 图形界面；命令行可用 `jfr print --events jdk.ExecutionSample rec.jfr`（JDK 自带 `jfr` 工具）做文本分析。

---

### 1.6 Arthas：在线诊断瑞士军刀

Arthas 是阿里开源的 Java 诊断工具，最大价值是**不重启、不改码**拿到「某次调用的入参出参」「方法内部耗时分布」「反编译确认线上到底跑的哪个版本」。

```bash
# ⚠️ curl 拉 jar 无版本锁定、无校验和有供应链风险:生产应走内部制品库/固定版本并校验 SHA-256;
#    attach agent 需同用户权限与安全审批,织入类命令(watch/trace)大流量方法慎用
curl -O https://arthas.aliyun.com/arthas-boot.jar   # 官方直链:https://arthas.aliyun.com/
java -jar arthas-boot.jar                    # 选择目标 java 进程 attach
```

高频命令速查：

| 命令 | 用途 | 示例 |
|------|--------|------|
| dashboard | 实时面板：线程/内存/GC 一屏总览 | `dashboard` |
| thread | 线程栈，最常用的是找最忙线程 | `thread -n 3`（最忙3个）/ `thread --state BLOCKED` |
| jad | 反编译确认线上真实代码 | `jad com.x.OrderService placeOrder` |
| watch | 观察方法入参/返回/异常 | `watch com.x.Svc method '{params,returnObj,throwExp}' -x 2` |
| trace | 方法内部调用链耗时 | `trace com.x.Svc method '#cost > 200'`（只看慢调用） |
| tt | 时间隧道：记录调用并重放 | `tt -t com.x.Svc method` → `tt -p -i 1000` |
| sc/dump | 查类来源 jar 与 class 文件 | `sc -d com.x.Svc`（查类从哪个 jar 加载） |
| heapdump | 导堆 dump | `heapdump --live /tmp/live.hprof` |
| profiler | 集成 async-profiler | `profiler start` → `profiler stop --format html` |
| vmtool | 直接查询 JVM 内对象 | `vmtool --action getInstances --className Cache -x 2` |

**使用红线**：
- `watch/trace` 大流量入口方法会放大延迟与内存（表达式求值开销 × QPS），只在低流量时段或指定条件（`'#cost > 200'`）使用；
- `redefine/retransform` 热更新在生产是双刃剑，改完必须同步修源码，否则下次发布回退；
- Arthas attach 的 agent 忘记 detach 会轻微影响性能，用完 `stop` 退出。

---

### 1.7 MAT：堆 dump 深度分析

MAT（Eclipse Memory Analyzer）适合离线深挖大 dump（支持几十 GB，需要给分析机足够内存 `-Xmx`）。三个杀手锏功能：

**① Leak Suspects 报告**：打开 dump 自动生成，按「可疑泄漏点」排序并画出疑点对象引用链。80% 泄漏看这个报告就有结论。

**② Dominator Tree（支配树）**：列出「谁支配了最多内存」——即删掉谁释放内存最多。右键 → Path to GC Roots（exclude weak/soft references）直接看到被谁引用着无法回收：

```mermaid
flowchart TD
    H["Heap Dump"] --> LS["Leak Suspects 报告<br/>自动疑似泄漏点"]
    H --> DT["Dominator Tree<br/>谁占内存最多"]
    H --> HI["Histogram<br/>按类聚合实例数"]
    DT --> PGR["Path to GC Roots<br/>exclude weak/soft refs"]
    LS --> CONCL["泄漏根因结论"]
    PGR --> CONCL
    HI --> COMP["两个时间点dump对比<br/>增长最快的类=嫌疑"]
```

**③ Histogram + 对比**：两个时间点的 dump 各出 histogram，diff 后增长最快的类就是泄漏嫌疑；配合「同 dump 内重复类检测」（Duplicate Classes）可发现 ClassLoader 泄漏。

**OQL 小技巧**：`SELECT * FROM byte[] b WHERE b.@retainedHeapSize > 100000000` 直接列出 retained 超 100MB 的字节数组。

**dump 文件体积参考**：1GB 堆 ≈ 1GB hprof（未压缩）；MAT 解析约需 1.5~2 倍堆大小内存，分析 32GB dump 建议 MAT 侧 -Xmx48g 以上机器。

---

### 1.8 async-profiler：CPU/分配热点火焰图

async-profiler 基于 perf_events + AsyncGetCallTrace，开销低（~1-3%），输出火焰图，专治「栈一直在变、jstack 抓不准」的热点。

```bash
# 一次性采样(推荐):采 30 秒自动停止并出图
asprof -d 30 -f /tmp/cpu.html $PID              # CPU 热点
asprof -d 30 -e alloc -f /tmp/alloc.html $PID   # 分配热点
asprof -d 30 -e lock -f /tmp/lock.html $PID     # 锁竞争
# 或 start/stop 两段式:start 不带 -f,stop 时给 -f
asprof start $PID && sleep 30 && asprof stop -f /tmp/cpu.html $PID
# 旧版语法 ./profiler.sh -d 30 -f /tmp/cpu.html $PID（已弃用,新版用 asprof）
```

火焰图怎么看：
- **横轴 = 采样占比（越宽占比越大）**，纵轴 = 调用栈深度（自下而上为调用方向）；
- 找「平顶」：宽而顶部平坦的火苗 = 热点集中，优先处理；
- 颜色无固定语义（默认按包名），不要按颜色猜性能。

适用判断：jstack 三连拍每次栈都不一样 → 说明热点分散或极短，直接上 async-profiler；反之热点稳定，jstack 就够。

---

### 1.9 命令速查卡（打印贴墙版)

```text
【一步定位 CPU】top -Hp PID → printf '%x\n' TID → jstack -l PID | grep -A 30 'nid=0x???' 
【GC 压力】jstat -gcutil PID 1000 → 看 O/M/E 列 + FGC 趋势
【谁占内存】jmap -histo PID | head -25 （不看live避免FGC）
【现场三件套】jstack -l PID > t.txt; jcmd PID GC.heap_info; cp gc.log 备份
【死锁】jstack -l PID | grep -A 5 'deadlock'
【线程数】ls /proc/PID/task | wc -l （含native）; jstack 里 '^"' | wc -l
【元空间】JDK11+ jcmd $PID VM.metaspace 看 committed/used 绝对值（JDK8 回退 jstat -gc 的 MC/MU;jstat -gcutil M 列是 used/committed,上限无限时长期 90%+ 是常态,不能作逼近溢出判据）
【容器137】先查 kubectl describe pod/events 与 memory.events 的 oom_kill 区分 OOMKilled/人工 kill/探针杀;dmesg 仅宿主机辅助
```

---

## 常见误区

| 误区 | 正确姿势 |
|------|---------|
| 上来就重启，不留现场 | 至少留 jstack + GC 日志 + OOM dump 配置兜底 |
| 只用 jstack 抓热点 | 栈时刻在变，采样一次是彩票；三连拍或火焰图才可信 |
| watch 大流量方法 | 表达式求值开销×QPS 会压垮进程，限流时段+条件过滤 |
| MAT 打开就下结论 | Leak Suspects 只是「嫌疑」，必须 Path to GC Roots 验证引用链 |
| 容器里装 host 的 JDK 工具去连容器进程 | attach 机制跨 namespace 失败，进容器执行或 ephemeral container |
| 认为 JFR 开销大不敢开 | profile 档位约 1%，生产常驻收益远大于损耗 |

---

## 面试题精选（含追问）

> 本节只给答题骨架，原理与命令细节见正文对应节；面试答题框架见姊妹库 33 章。

- **Q1 线上大量超时排查顺序？** 保现场→定症状→缩范围→验根因四步法（§1.1）。追问「工具都正常」：问题多半在 JVM 之下（网络重传 `ss -i`、DNS、磁盘 await、宿主机争抢、时钟漂移），或毛刺没抓到——上 JFR 常驻等复现。
- **Q2 jstack 三次都在 RUNNABLE 怎么继续？** 先看栈顶：`socketRead0`/`epollWait` 是等网络，纯业务方法且 top 显示烧 CPU 是热点在变（§1.3、07 章）。追问：热点短于采样间隔、极分散或要看分配/锁维度时快照法失效，必须 async-profiler 持续采样（§1.8）。
- **Q3 jcmd 为何替代 jmap/jstack/jinfo？** 统一入口且能力更全（§1.3）。追问：`GC.class_histogram -all` 与 `jmap -histo` 都可不触发 FGC；F-Queue 两者都有（`GC.finalizer_info`），但 finalize 已于 JDK 18（JEP 421）废弃。
- **Q4 生产能开 JFR 吗？** 能，default 档常驻、profile 档开销约 1% 按需叠加（§1.5）。追问：profile 采样更密（方法采样约 10ms→1ms）、事件更多。
- **Q5 Arthas watch 与 trace 区别？** watch 看单方法入参/返回值（数据面），trace 看调用链耗时（性能面）（§1.6）。追问：watch 对每次匹配求值、可能拷贝大对象，高 QPS 必须加条件（如 `#cost>200`）并低峰操作。
- **Q6 MAT 支配树 vs 直方图？** 直方图按浅堆聚合，支配树 retained size 才是「删掉它能释放多少」，泄漏分析以 retained 为准（§1.7、04 §4.4）。
- **Q7 止血与根因冲突？** 止血优先但留最小证据集（jstack+GC 日志+dump 配置）；例：疑似泄漏时摘一台小流量实例专做 dump、其余调大堆顶过大促，事后再分析。空间换时间的临时参数（如调大堆/上限）允许上线，但必须标注回滚时间点与责任人，到期未根治就回滚或升级处置，不能让临时参数沉淀成永久配置。禁止无证据重启循环掩盖问题。

---
## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 四步法 | 保现场→定症状→缩范围→验根因，动作前先想是否破坏现场 |
| 止血手段梯度 | 摘流量→重启→回滚→扩容→调参，破坏性从小到大 |
| jcmd 定位 | 现代统一入口：Thread.print/GC.heap_dump/VM.flags/NMT/JFR |
| jstat 读数 | O 高 FGC 涨不降=泄漏；E 陡峭=分配率高；M 高不落=元空间触顶 |
| JFR 价值 | ~1% 开销可常驻，出事后有完整事件回放，生产基线必备 |
| Arthas 红线 | watch/trace 大流量方法有放大效应，必须条件过滤+低峰使用 |
| MAT 三板斧 | Leak Suspects 定嫌疑、支配树看 retained、Path to GC Roots 验证 |
| 支配树本质 | X 支配 Y ⇒ 删 X 即释放 Y，retained size 才是真可回收量 |
| 火焰图判据 | 横宽=占比，找平顶；栈不稳定/热点分散时替代 jstack |
| RUNNABLE 陷阱 | socketRead0 等 native 阻塞也是 RUNNABLE，看栈顶定性 |
| 工具矩阵口诀 | 趋势看监控、现场 jcmd、热点 profiler、深挖 MAT、动态 Arthas |


## 本章出处

- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- [Arthas 官方文档](https://arthas.aliyun.com/)
- [async-profiler](https://github.com/async-profiler/async-profiler)
- [JEP 421](https://openjdk.org/jeps/421)（finalize 废弃）
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

[⬅️ 上一章](00-quick-index.md) · [📖 返回目录](README.md) · [➡️ 下一章](02-memory-regions.md)
