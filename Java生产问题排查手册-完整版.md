# Java 生产问题排查手册


> **定位**：面向生产环境的 Java 问题排查与解决方案手册。以 JVM 相关问题为主（内存、GC、CPU、线程、类加载、堆外/容器），按「**症状 → 定位 → 原理 → 解决**」四段式组织，既可当**应急快查手册**（线上出事时直接翻），也可当**体系化教程**（平时系统学）。
>
> **适用人群**：1 年以上 Java 后端工程师；对 JVM 有基本概念（堆/栈/GC 名词），但遇到线上问题不知道从哪下手，或知道工具却讲不清原理的工程师。
>
> **权威源声明**：本手册为 JVM 生产排查的**事实权威源**——命令、参数、默认值与版本事实以本手册为准（版本事实核实记录见 [13 章附录](13-appendix-references.md)）；面试答题框架与系统化复习见姊妹库 [java-interview-prep 第 33 章](https://github.com/regding/java-interview-prep/blob/main/33-jvm-production-troubleshooting.md)，两库说法不一致时以本手册为准并欢迎按勘误规范反馈。
>
> **版本口径**：徽章中的 JDK 8/11/17/21/25 是正文主讲的 LTS 基线；JDK 26/27 的默认变化（如 JDK 27 全环境默认 G1）单列在 [13 章附录](13-appendix-references.md)，每章章首亦有主讲版本与核实日期。

---

## 这本手册解决什么问题

生产问题的排查知识通常散落在博客、源码注释和一次次的故障复盘中，不成体系。本手册把它整理成三层：

```mermaid
flowchart LR
    A["线上异常<br/>症状/告警"] --> B{"00-快速索引<br/>症状匹配"}
    B --> C["对应章节"]
    C --> D["定位手段<br/>命令/工具/参数"]
    D --> E["原理解析<br/>为什么会发生"]
    E --> F["解决方案<br/>止血 + 根治 + 预防"]
    F --> G["11-生产案例集<br/>真实案例印证"]
```

每个问题域一章，每章统一结构：

| 结构段 | 内容 | 什么时候看 |
|--------|------|-----------|
| **📌 30 秒速览** | 本章核心结论速览 | 复习 / 快速回忆 |
| **背景原理** | 该问题域的底层机制 | 想搞懂"为什么" |
| **症状识别** | 典型表现、监控特征、误判排除 | 判断是不是这个问题 |
| **定位手段** | 具体命令、工具用法、输出怎么读 | 现场操作 |
| **解决方案** | 止血方案 → 根治方案 → 预防措施 | 落地修复 |
| **常见误区** | 高频踩坑点 | 避免二次事故 |
| **考点速查表** | 全章知识点一句话浓缩 | 最后过一遍 |

---

## 使用说明：三种模式

| 模式 | 场景 | 怎么用 |
|------|------|--------|
| **应急快查** | 线上正在出问题 | 直接打开 [00-快速索引](00-quick-index.md)，按症状找行 → 跳转对应章节「定位手段」 |
| **系统学习** | 平时提升 / 面试准备 | 按 [学习路线图](#学习路线图) 从 01 顺序读到 12，再读追加章 14/15，附录 13 最后，每章做一遍速查表 |
| **查漏补缺** | 只想补某个专题 | 目录表直达对应章节，先读「📌 30 秒速览」再决定是否细读 |

---

## 完整目录

| 文件 | 内容 | 关键词 |
|------|------|--------|
| [00-快速索引](00-quick-index.md) | 症状→原因→命令→章节 的总路由表，手册入口 | OOM/CPU/FGC/卡死 对照 |
| [01-排查方法论与工具箱](01-methodology-toolbox.md) | 排查四步法、止血优先原则、jcmd/jstat/jmap/jstack/JFR、Arthas、MAT、async-profiler 工具矩阵 | 工具选型 |
| [02-JVM运行时内存区域](02-memory-regions.md) | 堆/栈/元空间/代码缓存/直接内存布局，对象分配路径，内存水位怎么看 | 内存模型 |
| [03-OOM场景全景](03-oom-scenarios.md) | 7 种 OOM 的报错原文、根因分类、定位命令、解决方案对照 | heap space/metaspace/thread/direct buffer |
| [04-内存泄漏](04-memory-leak.md) | 泄漏 vs 正常缓存、经典泄漏模式（十类，非排名）、MAT 支配树实操、泄漏判定标准 | MAT/dominator tree |
| [05-GC基础与收集器演进](05-gc-fundamentals.md) | 分代假说、三色标记、安全点、CMS→G1→ZGC/Shenandoah 演进与选型 | 三色标记/写屏障 |
| [06-GC问题定位与调优](06-gc-tuning.md) | YGC 频繁/FGC 频繁/长停顿三大问题的定位流程、G1/ZGC 调优参数实战、GC 日志解读 | GC日志/停顿毛刺 |
| [07-CPU飙高](07-cpu-hot.md) | us/sy/wa 区分、top -Hp+printf 十六进制转换法、火焰图、正则回溯等高频根因 | top/arthas profiler |
| [08-线程与锁问题](08-thread-lock.md) | 死锁四条件与检测、线程池打满/拒绝策略、线程暴涨、服务假死 | jstack/死锁/线程池 |
| [09-类加载与元空间](09-classloading-metaspace.md) | 双亲委派、类加载器泄漏、动态类生成膨胀、NCDFE/CNFE 区分 | ClassLoader/元空间 |
| [10-堆外内存与容器环境](10-offheap-container.md) | DirectBuffer/Netty 堆外泄漏定位、K8s 内存 limit 与 OOMKilled(137)、CPU throttling、容器感知参数 | Netty/OOMKilled/throttle |
| [11-生产案例集](11-production-cases.md) | 10 个典型故障场景：症状→排查过程→根因→修复，含复盘要点 | 典型场景 |
| [12-JVM参数速查](12-jvm-flags.md) | 常用/易错参数表、容器推荐基线、各 JDK 版本默认值变化、危险参数黑名单 | 参数基线 |
| [14-虚拟线程排查](14-virtual-threads.md) | 追加章：jstack 看不见虚拟线程、dump_to_file JSON、pinning（JEP 491 分界）、carrier 饥饿、连接池配合 | 虚拟线程/pinning |
| [15-磁盘IO与文件描述符](15-disk-io-fd.md) | 追加章：iostat 判读、磁盘打满与 deleted 文件、Too many open files、日志/dump 治理 | iostat/fd/打满 |
| [13-附录·资料与版本事实](13-appendix-references.md) | JDK 版本时间线、GC 演进大事记、flag/诊断命令沿革、参考资料索引（逐条标核实状态，未核实条目单列） | 版本事实 |

> **追加章与阅读顺序**：14/15 为 P3 追加章，编号接在附录之后以免重排既有编号；阅读顺序为 00–12 → 14 → 15 → 13 附录（合并版亦按此顺序，附录置于最后）。

> 合并版单文件：[Java生产问题排查手册-完整版.md](Java生产问题排查手册-完整版.md)（全部章节按序合并，适合本地 Typora/VS Code 阅读）。

---

## 学习路线图

```mermaid
flowchart TD
    subgraph "第一阶段 · 建立框架"
        A["01 方法论与工具箱"] --> B["02 内存区域"]
        B --> C["05 GC基础"]
    end
    subgraph "第二阶段 · 核心问题域"
        C --> D["03 OOM全景"]
        D --> E["04 内存泄漏"]
        E --> F["06 GC调优"]
    end
    subgraph "第三阶段 · CPU与线程"
        F --> G["07 CPU飙高"]
        G --> H["08 线程与锁"]
    end
    subgraph "第四阶段 · 进阶与环境"
        H --> I["09 类加载与元空间"]
        I --> J["10 堆外与容器"]
    end
    subgraph "第五阶段 · 实战沉淀"
        J --> K["11 生产案例集"]
        K --> L["12 参数速查"]
        L --> M["13 附录"]
    end
```

追加章 14（虚拟线程）/15（磁盘IO与fd）在第五阶段后、附录 13 前读；已上 JDK 21+ 虚拟线程或常遇磁盘/fd 事故的团队可提前到第三阶段后。

**最小应急技能集**（如果只学一天）：`01 章`的四步法 + `00 章`快速索引 + `07 章`的 top -Hp 法 + `08 章`的 jstack 死锁分析 —— 覆盖约 70% 的线上突发场景。

---

## 生产状态表

| 文件 | 行数 | 状态 |
|------|------|------|
| README.md | 185 | ✅ 完成|
| 00-quick-index.md | 226 | ✅ 完成（含 5 张决策流程图）|
| 01-methodology-toolbox.md | 310 | ✅ 完成|
| 02-memory-regions.md | 227 | ✅ 完成|
| 03-oom-scenarios.md | 286 | ✅ 完成|
| 04-memory-leak.md | 174 | ✅ 完成|
| 05-gc-fundamentals.md | 220 | ✅ 完成|
| 06-gc-tuning.md | 242 | ✅ 完成|
| 07-cpu-hot.md | 191 | ✅ 完成|
| 08-thread-lock.md | 295 | ✅ 完成（状态机/死锁/线程池/暴涨/锁竞争/假死）|
| 09-classloading-metaspace.md | 195 | ✅ 完成（双亲委派/Metaspace/泄漏/CNFE-NCDFE）|
| 10-offheap-container.md | 241 | ✅ 完成（NMT/OOMKilled/throttling/Netty）|
| 11-production-cases.md | 186 | ✅ 完成（10 个典型故障场景+方法论）|
| 12-jvm-flags.md | 165 | ✅ 完成（参数表/容器基线/黑名单/版本变化）|
| 14-virtual-threads.md | 258 | ✅ 完成（P3 追加章：虚拟线程/pinning）|
| 15-disk-io-fd.md | 248 | ✅ 完成（P3 追加章：磁盘IO/fd）|
| 13-appendix-references.md | 109 | ✅ 完成（版本事实+来源索引，逐条标核实状态）|
| 合并版完整文件 | 3706 | ✅ 已生成|

全库章节合计 **3,573 行**（16 章，README 185 行，合并版 3706 行）、**39 张 mermaid 图**（章节 37 张 + README 2 张），全部章节按统一结构交付。

---

## 姊妹库

- [java-interview-prep](https://github.com/regding/java-interview-prep)：Java 后端资深工程师/架构师面试复习宝典（34 章）。分工：**本手册为 JVM 生产排查事实权威源**（命令/参数/默认值/版本事实以此为准）；面试答题框架见姊妹库 [第 33 章 · JVM 生产排查实战](https://github.com/regding/java-interview-prep/blob/main/33-jvm-production-troubleshooting.md)，该章只保留答题结构并回链本手册，不再复制维护同一批事实。

---

## 勘误与反馈

发现事实错误、命令照做出错或版本过期，请提 Issue：标题注明章节，内容附行号、原文、你的 JDK/工具版本与出处链接。确认属实的勘误会记入 [CHANGELOG.md](CHANGELOG.md)。

## 更新日志

见 [CHANGELOG.md](CHANGELOG.md)。

## 许可证

双许可：文档内容（全部 .md）采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)（署名后可自由分享、改编）；`tools/` 脚本采用 [MIT](LICENSE-MIT)。文档许可全文见 [LICENSE](LICENSE)。

---

## 维护约定

- 内容以 **JDK 8 / 11 / 17 / 21 / 25** 为主基线（生产主流 LTS），新特性标注适用版本起始。
- 版本号、JEP 编号、工具版本以 `13-附录` 的核实记录为准（初核 2026-08、关键条目 2026-12-08 复核）；附录中标注「未核实」的条目（JDK 26、MAT/VisualVM/JMC 版本、Oracle 支持周期等）尚未逐条核实，不要当已核实事实引用。
- 11 章案例除案例 1 有具体出处外，其余为公开社区案例综合、数字为示意值，来源口径见该章章首。

---

# 00 · 快速索引：症状 → 定位 → 解决 路由表

> 主讲版本：JDK 8/11/17/21/25（命令差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **本章定位**：整本手册的入口。线上出问题时，从这里按症状找到「第一反应动作」和对应章节。
>
> **权威源声明**：本手册为 JVM 生产排查的事实权威源，命令、参数与默认值以本手册为准；面试答题框架见姊妹库 [java-interview-prep 第 33 章](https://github.com/regding/java-interview-prep/blob/main/33-jvm-production-troubleshooting.md)。
>
> **📌 30 秒速览**
> 1. 先止血再查根因：能重启的先重启/摘流量，保住现场（堆 dump + GC 日志 + 线程 dump）再动。
> 2. 症状分六大类：**内存类（OOM/上涨）、GC 类（停顿/频繁）、CPU 类、线程类（卡死/打满，含虚拟线程）、环境类（容器）、磁盘/fd 类**——先归类，再进章节。
> 3. 80% 的突发问题用四条命令起步：`jcmd <pid> VM.uptime`（确认进程状态）→ `top -Hp`（CPU 归属）→ `jstat -gcutil`（GC 压力）→ `jstack`（线程现场）。
> 4. 所有 dump/日志先落盘再分析：只有 `jmap -dump:live` 与 `jcmd GC.heap_dump`（默认）会先触发 Full GC，大堆慎用；不带 `:live` 的 `jmap -dump` 或 `jcmd GC.heap_dump -all` 不触发 FGC 但会包含垃圾对象，低开销采集优先 JFR。

---

## 使用方法

1. 在下面「症状总路由表」里找到最像的一行；
2. 点开对应章节，直接跳到该章的「定位手段」一节照着做；
3. 拿不准就先跑「黄金五分钟」采集包（见文末），把现场保住。

---

## 症状总路由表

### A. 内存类

| # | 症状 | 高概率原因 | 第一反应命令 | 详见 |
|---|------|-----------|-------------|------|
| A1 | 报错 `OutOfMemoryError: Java heap space` | 大对象查询/无界缓存/泄漏 | `-XX:+HeapDumpOnOutOfMemoryError` 的 dump + MAT | [03 §3.2](03-oom-scenarios.md) |
| A2 | 报错 `OutOfMemoryError: Metaspace` / `Metadata GC Threshold` | 动态类生成失控（Groovy/CGLIB/反射） | JDK 11+ `jcmd VM.metaspace`+`VM.classloader_stats` / MAT 查 ClassLoader 数量（`GC.class_stats` 仅 JDK 8–13，14 弃用、15 移除） | [03 §3.3](03-oom-scenarios.md)、[09](09-classloading-metaspace.md) |
| A3 | 报错 `unable to create new native thread` | 线程数暴涨（递归创建/线程池误用） | `jstack` + `ls /proc/<pid>/task \| wc -l` | [03 §3.5](03-oom-scenarios.md)、[08 §8.4](08-thread-lock.md) |
| A4 | 报错 `Direct buffer memory` | Netty/NIO 堆外泄漏或超限 | `pmap` 对比增长 + Netty 泄漏检测开关 | [03 §3.6](03-oom-scenarios.md)、[10 §10.2](10-offheap-container.md) |
| A5 | 报错 `GC overhead limit exceeded` | 堆快满且 GC 空转（98% 时间回收<2%） | 按 A1 处理（本质是堆 OOM 前兆） | [03 §3.7](03-oom-scenarios.md) |
| A6 | 内存缓慢上涨、重启后复发，暂未 OOM | 缓存无淘汰策略 / 泄漏 / 元空间涨 | 隔天对比两份 dump（MAT 对比直方图） | [04](04-memory-leak.md) |
| A7 | RSS 远大于 Xmx（容器里被 kill） | 堆外+元空间+线程栈超出容器 limit | `NMT summary` + 容器 memory limit 核对 | [10 §10.2-10.3](10-offheap-container.md) |
| A8 | 进程突然消失、退出码 137 | 只说明死于 SIGKILL：OOMKilled/人工 kill -9/探针杀均可 | 先查 `kubectl describe pod`/events 与 cgroup v2 `memory.events` 的 `oom_kill`（`dmesg` 仅宿主机辅助，容器内通常无权限） | [10 §10.3](10-offheap-container.md) |

### B. GC 类

| # | 症状 | 高概率原因 | 第一反应命令 | 详见 |
|---|------|-----------|-------------|------|
| B1 | YGC 频繁（每秒多次） | Eden 太小 / 短命对象分配速率过高 | `jstat -gcutil <pid> 1000` 看 YGC 频率与晋升量 | [06 §6.2](06-gc-tuning.md) |
| B2 | FGC 频繁但老年代回收不掉 | 内存泄漏 / 元空间触顶 / `System.gc()` | `jstat -gcutil` + dump 分析 + 查调用来源 | [06 §6.3](06-gc-tuning.md) |
| B3 | 单次 GC 停顿几百 ms～秒级 | 大堆 Full GC / G1 Humongous / 跨代引用扫描 | 开 GC 日志看停顿构成（`-Xlog:gc*`） | [06 §6.4](06-gc-tuning.md) |
| B4 | 服务周期性毛刺（如每 30 分钟一次） | 定时任务大对象 / 缓存批量过期 / swap | GC 日志时间点对齐业务日志 | [06 §6.4](06-gc-tuning.md)、[11 §11.8](11-production-cases.md) |
| B5 | `Allocation Failure` 占满日志 | Eden 分配过快 | 加大新生代或排查分配热点（JFR Allocation profiling） | [06 §6.2](06-gc-tuning.md) |
| B6 | G1 出现 `to-space exhausted` / Full GC | 混合回收跟不上 / 大对象泛滥 | 看 humongous 区块占比；G1HeapRegionSize 须 2 的幂、1–32M 且改后需重启（见 05 章） | [06 §6.5](06-gc-tuning.md) |

### C. CPU 类

| # | 症状 | 高概率原因 | 第一反应命令 | 详见 |
|---|------|-----------|-------------|------|
| C1 | `us` 高（用户态 90%+） | 业务死循环 / 正则回溯 / 序列化热点 / GC 线程 | `top -Hp <pid>` 找线程 → `printf '%x'` → jstack 对号 | [07 §7.2](07-cpu-hot.md) |
| C2 | `sy` 高（内核态高） | 频繁系统调用/锁竞争/上下文切换 | `vmstat`/`pidstat -w` 看上下文切换次数 | [07 §7.6](07-cpu-hot.md) |
| C3 | CPU 高但 jstack 里业务线程都 WAITING | GC 线程在烧 CPU（并发标记/Full GC） | `jstat -gcutil` 看是否在疯狂 GC | [07 §7.4](07-cpu-hot.md) |
| C4 | 容器内 CPU 打满但限流不均 / RT 毛刺 | cgroup CPU throttling | `/sys/fs/cgroup/cpu.stat` 看 nr_throttled | [10 §10.4](10-offheap-container.md) |
| C5 | 压测时 CPU 上不去、吞吐上不去 | 锁竞争 / 线程池太小 / IO 阻塞 | jstack 多次采样看 BLOCKED 分布 | [08 §8.5](08-thread-lock.md) |

### D. 线程与响应类

| # | 症状 | 高概率原因 | 第一反应命令 | 详见 |
|---|------|-----------|-------------|------|
| D1 | 接口全部超时、进程还在（假死） | 死锁 / 线程池队列堆积 / 下游阻塞 | `jstack` 连抓 3 次（间隔 5s）对比线程状态 | [08 §8.2/§8.6](08-thread-lock.md) |
| D2 | jstack 直接显示 "Found one Java-level deadlock" | 死锁（锁顺序不一致等） | 按 dump 里提示的两条线程链路改加锁顺序 | [08 §8.2](08-thread-lock.md) |
| D3 | 线程池打满、队列无限增长 | 任务耗时突增 / 线程池参数不合理 / 无界队列 | dump 看 pool 线程都在执行什么 | [08 §8.3](08-thread-lock.md)、[11 §11.4](11-production-cases.md) |
| D4 | 大量线程 BLOCKED on 同一把锁 | 慢 SQL/慢下游持锁时间长 | dump 统计 blocked 目标锁地址 | [08 §8.5](08-thread-lock.md)、[11 §11.3](11-production-cases.md) |
| D5 | 线程数持续上涨到几千 | 未复用的线程池 / Timer 滥用 / 库 bug | `jstack` 看线程名分布统计 | [08 §8.4](08-thread-lock.md) |
| D6 | 部分 RT 长尾、其他正常 | 个别线程卡在 IO/锁（如连接池耗尽） | 抓 dump 找 WAITING on 连接池 acquire | [08 §8.6](08-thread-lock.md)、[11 §11.10](11-production-cases.md) |
| D7 | 用了虚拟线程，jstack 线程很少但请求全卡 | 请求在虚拟线程里、传统 dump 看不见；或 pinning 占满 carrier | `jcmd Thread.dump_to_file -format=json` 双份抓现场（JDK 21+） | [14 §14.3/§14.4](14-virtual-threads.md) |
| D8 | CPU 不高、吞吐塌陷（虚拟线程服务） | carrier 被 pin/CPU 型任务占满，或全 park 在连接池 acquire | JSON dump 按栈顶聚合 + JFR `jdk.VirtualThreadPinned` | [14 §14.6/§14.7](14-virtual-threads.md) |

### E. 类加载与环境类

| # | 症状 | 高概率原因 | 第一反应命令 | 详见 |
|---|------|-----------|-------------|------|
| E1 | `NoClassDefFoundError`（第一次好第二次坏） | 类初始化失败（静态块抛异常）后缓存 | 看完整异常链里的 `Caused by` | [09 §9.4](09-classloading-metaspace.md) |
| E2 | `ClassNotFoundException` | 依赖缺失 / 类加载器隔离（Tomcat/JarHell） | `-verbose:class` 或 `-Xlog:class+load` | [09 §9.4](09-classloading-metaspace.md) |
| E3 | 热更新/脚本引擎跑久了元空间涨 | ClassLoader 泄漏 | MAT 查重复类与 ClassLoader 实例 | [09 §9.3](09-classloading-metaspace.md)、[11 §11.5](11-production-cases.md) |
| E4 | 容器里堆设成物理机一半仍被杀 | JVM 没感知容器 limit / 堆外超限 | 确认 JDK 版本 ≥8u191 且配 MaxRAMPercentage | [10 §10.3](10-offheap-container.md) |

### F. 磁盘与文件描述符类

| # | 症状 | 高概率原因 | 第一反应命令 | 详见 |
|---|------|-----------|-------------|------|
| F1 | load 高、CPU 不高、`wa` 高 | 磁盘 IO 等待（D 状态计入 load） | `iostat -xz 1` 看 await/%util（丢弃首行） | [15 §15.1/§15.2](15-disk-io-fd.md) |
| F2 | 磁盘打满 / `No space left on device` | 日志/dump 无轮转、deleted 未关文件、inode 耗尽 | `df -h`+`df -i` → `du -xhd1` 下钻 → `lsof +L1` | [15 §15.3](15-disk-io-fd.md) |
| F3 | 报错 `Too many open files` | fd 泄漏（连接/文件未关）或上限太低 | `ls /proc/<pid>/fd \| wc -l` 对照 `/proc/<pid>/limits` 并按类型聚合 | [15 §15.4](15-disk-io-fd.md) |

---

## 五张症状决策流程图

### 内存上涨 / OOM 怎么查

```mermaid
flowchart TD
    S["内存告警或OOM"] --> Q1{"有OOM报错原文吗"}
    Q1 -->|"有"| T1{"看报错类型"}
    T1 -->|"heap space"| H1["03章 heap space路径<br/>dump+MAT找大对象"]
    T1 -->|"Metaspace"| H2["03章+09章<br/>查动态类与ClassLoader"]
    T1 -->|"native thread"| H3["03章+08章<br/>数线程+dump"]
    T1 -->|"Direct buffer"| H4["03章+10章<br/>Netty/pmap"]
    Q1 -->|"没有,只是涨"| Q2{"FGC后老年代回落吗"}
    Q2 -->|"回落,又快速涨"| H5["分配速率过高→06章"]
    Q2 -->|"不回落"| H6["疑似泄漏→04章<br/>隔段时间两次dump对比"]
    Q2 -->|"RSS远大于堆"| H7["堆外问题→10章 NMT"]
```

### CPU 100% 怎么查

```mermaid
flowchart TD
    S["CPU飙高"] --> Q1{"top看us还是sy"}
    Q1 -->|"us高"| Q2{"jstat在疯狂GC吗"}
    Q2 -->|"是"| H1["GC问题→06章<br/>GC线程吃CPU"]
    Q2 -->|"否"| H2["top -Hp找线程<br/>nid十六进制对jstack<br/>07章标准四步法"]
    Q1 -->|"sy高"| H3["上下文切换/系统调用<br/>vmstat+pidstat→07章"]
    H2 --> Q3{"栈上是正则/循环/序列化?"}
    Q3 -->|"是"| H4["定位代码行→修复"]
    Q3 -->|"栈一直在变"| H5["async-profiler火焰图"]
```

### 服务卡顿/毛刺怎么查

```mermaid
flowchart TD
    S["接口RT毛刺"] --> Q1{"毛刺时间点与GC日志吻合吗"}
    Q1 -->|"吻合"| T1{"什么类型的停顿"}
    T1 -->|"FGC"| H1["06章 FGC路径"]
    T1 -->|"YGC频繁累计"| H2["06章 YGC路径<br/>分配速率问题"]
    T1 -->|"G1混合回收长"| H3["06章 G1调优<br/>Humongous排查→11章案例7"]
    Q1 -->|"不吻合"| Q2{"jstack有线程大面积BLOCKED/WAITING吗"}
    Q2 -->|"有"| H4["锁/线程池/下游→08章"]
    Q2 -->|"没有"| Q3{"swap/磁盘IO/网络"}
    Q3 -->|"swap in高"| H5["内存超卖→关swap或降堆"]
    Q3 -->|"IO await高"| H6["磁盘IO排查→15章"]
```

### 进程假死/无响应怎么查

```mermaid
flowchart TD
    S["进程在但不响应"] --> Q1{"jstack能抓出来吗"}
    Q1 -->|"能,提示deadlock"| H1["08章 死锁修复"]
    Q1 -->|"能,大量WAITING"| H2["看等待目标:<br/>连接池?锁?下游HTTP?→08章"]
    Q1 -->|"能,线程池满"| H3["08章 线程池打满路径"]
    Q1 -->|"抓不出来/jstack也挂"| Q2{"CPU高吗"}
    Q2 -->|"低"| H4["疑似安全点/长时间VM操作<br/>或swap颠簸→06章/10章"]
    Q2 -->|"高"| H5["C1/C2编译线程或GC线程<br/>→07章火焰图"]
```

### 容器内异常怎么查

```mermaid
flowchart TD
    S["容器内Java异常"] --> Q1{"退出码"}
    Q1 -->|"137/SIGKILL"| H1["10章:先分 OOMKilled/人工kill-9/探针杀<br/>查 kubectl events 与 memory.events"]
    Q1 -->|"143/SIGTERM"| H2["只说明收到 SIGTERM:滚动发布/驱逐/探针/人工 kill 均可<br/>查 events 与探针区分"]
    Q1 -->|"还在跑但RT差"| Q3{"cpu.stat throttled?"}
    Q3 -->|"throttled高"| H4["10章: CPU限额/分片调整"]
    Q3 -->|"不高"| H5["按普通症状流程<br/>A/B/D分类处理"]
```

---

## 黄金五分钟：现场保全清单

出事后 **5 分钟内**按序执行（假设进程号 `$PID`），全部输出落到独立目录：

```bash
# ⚠️ 前置:与目标进程同用户(attach 权限);先 df -h 确认落盘空间(堆 dump 可达数十 GB);
#    容器内 /tmp 可能是小 tmpfs 且重启即失,优先挂持久卷;dump 含敏感数据,传输/留存走合规通道
INCIDENT_DIR=/tmp/incident-$(date +%m%d%H%M); mkdir -p "$INCIDENT_DIR"; cd "$INCIDENT_DIR" || exit 1
df -h . > df.txt
# ① 进程基本盘（秒级）
jcmd $PID VM.uptime > uptime.txt; jcmd $PID VM.flags > vmflags.txt
jcmd $PID GC.heap_info > heapinfo.txt
# ② 线程现场优先(无损、秒级,连抓 3 次)——先于长采样,避免现场演化丢失
for i in 1 2 3; do jstack -l $PID > thread-dump-$i.txt; sleep 5; done
# ③ GC 现场（30 秒采样放后面,不要阻塞线程现场）
jstat -gcutil $PID 1000 30 > gcutil.txt
jcmd $PID VM.log list 2>/dev/null || true      # 运行时日志配置(jcmd 没有 GC.log_info 子命令)
# ④ 若怀疑 CPU：top 首帧是自启动平均值,取第二帧
top -b -H -d 1 -n 2 -p $PID > top-hp.txt
# ⑤ 内存现场（⚠️ 默认先 Full GC,大堆停顿可达分钟级;优先已有 HeapDumpOnOOM 文件;
#    服务还活着且堆大时慎取,或用 -all 不触发 FGC 但含垃圾对象;文件已存在会失败需 -overwrite）
# jcmd $PID GC.heap_dump "$INCIDENT_DIR/heap.hprof"   # 可选,确认停顿可接受再执行
```

> 注意：`jmap -dump:live` 与 `jcmd GC.heap_dump` 都会先触发 Full GC；几十 GB 大堆且服务还活着时，优先依赖 `-XX:+HeapDumpOnOutOfMemoryError` 已生成的 dump，或改用 JFR 低开销采集。

采完这五样，无论后面怎么处置（重启/回滚），根因分析都有据可依。之后进入对应章节走完整个定位链路。

---

## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 止血优先 | 先摘流量/重启保 SLA，但必须先留现场（dump+日志+jstack） |
| 六大症状分类 | 内存/GC/CPU/线程（含虚拟线程）/环境/磁盘fd，先归类再进章节，不要上来就猜 |
| 虚拟线程现场 | jstack 看不见 parked 虚拟线程；dump_to_file JSON + Thread.print -l 双份抓（14 章） |
| 磁盘/fd 现场 | wa 高看 iostat await；打满查 deleted 文件；fd 泄漏先计数聚合（15 章） |
| 四条起步命令 | `jcmd VM.uptime`、`top -Hp`、`jstat -gcutil`、`jstack` |
| dump 触发 FGC | live dump 会 Full GC，大堆在线慎取，靠 OOM 自动 dump 兜底 |
| OOM 报错即路由 | heap→03/metaspace→03+09/thread→03+08/direct→03+10 |
| 退出码 137/143 | 137=SIGKILL（OOMKilled/人工 kill -9/探针杀均可）、143=SIGTERM（滚动发布/驱逐/探针/人工均可），靠 kubectl events 与 cgroup memory.events 区分，不要只凭退出码归因 |
| us vs sy | us 高查应用（含 GC 与用户态自旋 CAS/pause）；sy 高查系统调用/futex 唤醒/上下文切换 |
| 假死三连拍 | jstack 每 5 秒抓一次连抓 3 次，看线程状态演化而不是单帧 |
| 现场落盘 | 所有诊断输出先写文件再分析，避免处置动作覆盖证据 |


## 本章出处

- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- 各症状对应章节的「本章出处」
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

---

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

---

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

---

# 03 · OOM 场景全景：7 种溢出的定位与解决

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. OOM 不是一种病，是七种病共用一个名字——`OutOfMemoryError:` 后面的短语才是病灶：heap space / Metaspace / native thread / Direct buffer / GC overhead / Compressed class space / requested array size；signal 类进程崩溃不是 OOM（HotSpot 的 OOM reason 没有 signal 后缀），走 §3.9 的 hs_err 分析。
> 2. 第一动作永远是**拿到报错全文和 dump**：启动参数兜底 `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=... -XX:+ExitOnOutOfMemoryError`（容器环境建议加 Exit 让 K8s 重建）。
> 3. 七种里只有 heap space 和 GC overhead 是「堆」的问题；Metaspace/Compressed class 是类元数据；native thread/Direct buffer 是堆外资源——用 jstat/NMT 先分流再深挖。
> 4. 止血通用三板斧：重启恢复 → 调大对应上限（仅当确认是容量型而非泄漏）→ 根因修复后才能撤掉临时参数。

---

### 3.1 总分流：先看清报错原文

```mermaid
flowchart TD
    OOM["OutOfMemoryError 报错"] --> R{"读报错尾部短语"}
    R -->|"Java heap space"| H1["§3.2 堆溢出"]
    R -->|"GC overhead limit"| H2["§3.7 堆空转前兆"]
    R -->|"Metaspace"| H3["§3.3 元空间"]
    R -->|"Compressed class space"| H4["§3.4 类空间"]
    R -->|"unable to create new native thread"| H5["§3.5 线程耗尽"]
    R -->|"Direct buffer memory"| H6["§3.6 直接内存"]
    R -->|"Requested array size"| H7["§3.8 超限请求"]
    R -->|"mmap failed / native 申请失败"| H8["§3.9 native层"]
    H1 --> DUMP["分析dump(MAT)→04章方法"]
    H2 --> DUMP
    H3 --> CLS["VM.metaspace/classloader_stats(11+)+MAT重复类→09章"]
    H5 --> THR["线程数统计→08章"]
    H6 --> OFFH["NMT+pmap→10章"]
```

生产基线参数（建议带上，但先读警告再抄）：

```bash
-XX:+HeapDumpOnOutOfMemoryError        # OOM 时自动 dump
-XX:HeapDumpPath=/data/logs/oom/       # dump 落盘目录(持久卷,确保磁盘够)
-XX:+ExitOnOutOfMemoryError            # OOM 即 _exit(3):退出码 3、无 core/hs_err,交编排系统重建
-XX:+CrashOnOutOfMemoryError           # 更激进:留 core + hs_err 再退出(与 Exit 二选一)
```

> ⚠️ **边界与二次故障**：① `ExitOnOutOfMemoryError` 在 JDK 21 上**不覆盖** `Direct buffer memory` 与 `unable to create new native thread` 两类 OOME（JDK-8257790），这两类不会触发退出，不要假设容器一定靠它重建，须配合探针/编排策略；其他 Java 层 OOME 是否触发亦取决于抛出路径，须实测；② `CrashOnOutOfMemoryError` 的 core 仅在 `ulimit -c` 允许时产生，且 core 可达数十 GB；③ HeapDumpOnOOM 本身有停顿、可能打满磁盘造成二次故障，dump 含敏感数据须落持久卷并走合规传输/留存；④ 需要自定义钩子时另有 `-XX:OnOutOfMemoryError=<cmd>`（高危可执行命令，命令内容须严格审计）。

---

### 3.2 OutOfMemoryError: Java heap space

**症状**：报错直接抛出；或先出现响应变慢（FGC 风暴）随后崩溃。监控上老年代 100%、FGC 连发。

**根因三大类**：

| 类型 | 典型场景 | 特征 |
|------|---------|------|
| 真泄漏 | 缓存无界、集合只加不减、监听器未注销 | FGC 后占用阶梯式上升不回落 |
| 容量不足 | 流量/数据量涨了，堆没跟上 | FGC 后能回落但很快又满，dump 里无异常大对象 |
| 瞬时大对象 | 一次性查询全表、导出百万行 Excel、上传大文件解析 | 单次操作触发，dump 有巨型 byte[]/List |

**定位流程**：

```mermaid
flowchart TD
    S["heap space OOM"] --> Q1{"有OOM dump吗"}
    Q1 -->|"没有"| A1["检查HeapDumpOnOOM配置<br/>下次发生前先靠jmap -histo采样"]
    Q1 -->|"有"| A2["MAT打开→Leak Suspects"]
    A2 --> Q2{"支配树首位是什么"}
    Q2 -->|"巨型数组/集合"| B1["Path to GC Roots<br/>找持有它的业务对象→代码修复"]
    Q2 -->|"某业务类实例几十万"| B2["按类聚合看引用链<br/>典型:缓存/Session/监听器"]
    Q2 -->|"看不出异常,普遍偏多"| B3["对比历史dump判断增长速率<br/>确认是否容量不足→扩容调堆"]
```

```bash
# 没条件拿 dump 时的轻量手段
jmap -histo $PID | head -30              # 不触发FGC的直方图(含垃圾)
jcmd $PID GC.class_histogram             # live版,触发FGC,更准
# MAT 命令行批量解析(服务器本地小堆dump可用)
./ParseHeapDump.sh heap.hprof org.eclipse.mat.api:suspects ...
```

**解决方案对照**：

| 根因 | 止血 | 根治 |
|------|------|------|
| 无界缓存 | 重启 + 加监控告警 | 换 Caffeine 设 maximumSize/expiry；或加淘汰策略 |
| 全量查询/导出 | 重启 | 改分页/流式处理(MySQL fetchSize、EasyExcel SAX)；导出走异步任务 |
| 容量不足 | 扩堆/扩实例 | 压测重定容量基线，配好告警提前量 |
| 泄漏 | 定时滚动重启(标注临时) | 按 04 章 dump 对比法找到引用链修复 |

---

### 3.3 OutOfMemoryError: Metaspace

**症状**：报错 `Metaspace`；元空间 committed/used 绝对值持续上涨且 FGC 后不回落（jstat M 列是 used/committed，上限无限时长期 90%+ 是常态，不能作逼近溢出判据）；常见于 Groovy/BeanShell 脚本引擎、大量动态代理（CGLIB）、反射字节码膨胀、热部署容器的应用。

**根因**：
1. **类元数据真泄漏**：动态生成的 Class 无法卸载（其 ClassLoader 被 ThreadLocal/静态集合持有），每次生成新类元空间就涨一块；
2. **动态类生成失控**：脚本每执行一次编译一个新类名（如 `Script12345`），CGLIB 每次为子类起新名字；
3. **上限设太小**：`MaxMetaspaceSize` 显式设小了，正常应用装不下。

**定位命令**：

```bash
jcmd $PID VM.metaspace              # JDK11+:committed/used 绝对值(判据看这个,不看 jstat M 列百分比)
jcmd $PID VM.classloader_stats      # JDK11+ 主用:各 ClassLoader 类数/元空间占用
jstat -gc $PID                      # JDK8 回退:看 MC/MU 绝对值;-gcutil 的 M 列仅作趋势参考(used/committed)
# ⚠️ GC.class_stats 仅 JDK 8-13 可用(14 弃用、15 移除,JDK-8235334/8232759),默认请求 Full GC,
#    大堆慎用、切勿定时轮询;JDK8 需启动加 -XX:+UnlockDiagnosticVMOptions。11+ 用上面两条+MAT
jcmd $PID GC.class_histogram -all | head   # 实例级直方图(-all 不触发 FGC,含垃圾)
# 关键证据:类的数量是否持续增长——用 VM.metaspace/类计数低频采样,不要 watch class_stats(每分钟一次 FGC)
for i in 1 2 3; do jcmd $PID VM.metaspace | head -5; sleep 60; done  # JDK11+;JDK8 改 jstat -gc $PID 看 MC/MU
```

MAT 验证：打开 dump → Histogram → 按 ClassLoader 分组 → 发现成百上千个 `groovy.lang.GroovyClassLoader` / `Enhancer...ByCGLIB` 实例即为实锤。

**解决方案**：

| 场景 | 方案 |
|------|------|
| Groovy 脚本引擎 | 复用同一个 CompilerConfiguration/ClassLoader；脚本缓存化（同源只编译一次）；旧 loader 用完显式 `GroovyClassLoader.clearCache()`/`close()`，或 `GroovyShell.resetLoadedClasses()` 清理已加载类（不存在 `GroovySystem.getRuntimeVariables()` 这一方法） |
| CGLIB 动态代理 | 确认代理类有缓存（Spring AOP 默认有）；避免运行期对同一接口反复 `Enhancer.create()` |
| 反射膨胀 | JDK18 起 core reflection 由 MethodHandle 重写（JEP 416），旧式 inflation/动态字节码 stub 机制被替换（仅启动早期与 `-Djdk.reflect.useDirectMethodHandle=false` 回退保留）；高频反射改 MethodHandle/LambdaMetafactory 或缓存 Method/Field 静态常量 |
| 上限太小 | 观察稳定水位后上调 MaxMetaspaceSize（默认无上限，显式设过就要复核） |
| 真 ClassLoader 泄漏 | 按 09 章 §9.3 引用链分析法修 ThreadLocal/静态持有 |

---

### 3.4 OutOfMemoryError: Compressed class space

**症状**：`java.lang.OutOfMemoryError: Compressed class space`。压缩指针开启（默认）时，Klass 元数据放在一块专用区域，`CompressedClassSpaceSize` 默认 1G 且**必须连续虚拟地址**。

**要点**：
- 它是元空间的一部分，但上限独立；MaxMetaspaceSize 调大不会救它；
- 报这个错说明 Klass 结构（非方法字节码）把 1G 用满了——几乎必然伴随海量动态类生成，处理思路同 §3.3；
- 极端情况可 `-XX:CompressedClassSpaceSize=2g` 上调（需确认虚拟地址空间充裕）；关闭压缩指针可彻底取消此区域但整体性能受损，不建议为绕问题而关。

---

### 3.5 OutOfMemoryError: unable to create new native thread

**症状**：报错原文即含义——OS 层面无法为新线程分配栈。此时堆可能还很空！这是最容易被误判为内存问题的「假 OOM」。

**根因排查顺序**（从高频到低频）：

| # | 根因 | 检查命令 |
|---|------|---------|
| 1 | 应用线程数失控（递归创建、循环 new Thread、线程池嵌套） | `ls /proc/$PID/task \| wc -l`；jstack 统计线程名分布 |
| 2 | ulimit -u（max user processes）打满 | `ulimit -u`；`cat /proc/$PID/status \| grep Threads` |
| 3 | cgroup pids.max 限制（容器） | 先 `cat /proc/$PID/cgroup` 定位本进程 cgroup 路径，再读该目录下 `pids.current` vs `pids.max`（v2 统一层级为 `<cgroup路径>/pids.*`；v1 才是 `/sys/fs/cgroup/pids/pids.*`，照抄 v1 路径在 v2 上文件不存在） |
| 4 | 内存不足以映射栈（RSS 已顶到 limit） | NMT 看 Thread 分类 = Xss×N 的理论值 |
| 5 | 内核 pid_max / threads-max 全局上限 | `cat /proc/sys/kernel/pid_max` |

**解决方案**：

```bash
# ① 先看是谁在疯狂建线程
jstack -l $PID | grep '^"' | sed 's/^"\(.*\)".*/\1/' | sed -E 's/[0-9]+/-/g' | sort | uniq -c | sort -rn | head -20
# 注:awk '{print $2}' 取到的是 #23 线程号不是线程名;上面先取引号内全名,再把数字段归一化(pool-1-thread-2→pool---thread--)
# 线程名形如 pool-N-thread-X 说明是某个池;Unnamed/匿名栈要重点查

# ② OS 层临时放宽(治标)——⚠️ 在当前 shell 执行 ulimit 对已运行进程/systemd 服务无效,
#    须改服务配置(LimitNPROC=/limits.conf)并重启服务才生效;sysctl 需 root、影响整机,
#    改前评估、留回滚,不要在故障现场盲改全局参数
# ulimit -u 65535        # 仅对当前 shell 及其子进程有效
# sysctl kernel.pid_max=4194304   # 全局参数,慎改

# ③ 应用层根治
#    - 降低 Xss(如 512k)让同等内存支持更多线程(仅当栈使用浅)
#    - 线程池统一管理:禁止裸 new Thread,统一走 ThreadPoolManager 注册
#    - 虚拟线程(JDK21+)适合高并发IO密集,替代万级平台线程需求
```

> **易混辨析**：`StackOverflowError` 是单线程栈深度超 -Xss（递归太深），与线程数量无关；本节错误是线程总数超限，两者机制完全不同。

---

### 3.6 OutOfMemoryError: Direct buffer memory

**症状**：`(MaxDirectMemorySize)` 尾注或 `Direct buffer memory` 字样。Netty/NIO 应用高发。

**原理**：DirectByteBuffer 在堆里只是个小壳（记录地址），真实内存由 Bits.reserveMemory 向 `MaxDirectMemorySize`（默认 ≈ -Xmx）申请；堆壳被回收后 native 内存依赖 Cleaner/CleanerImpl 在 GC 时释放——**如果分配速率快于 GC 频率，native 已超限但 GC 还没跑，就报错**（JDK8u262+ 行为有优化，超限时主动 System.gc() 触发 cleaner，但仍可能失败）。

**定位步骤**：

```mermaid
flowchart TD
    S["Direct buffer memory"] --> Q1{"用的什么库"}
    Q1 -->|"Netty"| N1["泄漏检测 simple/advanced 看 LEAK 块<br/>PARANOID 全量追踪仅测试/灰度(需重启生效)"]
    Q1 -->|"自写NIO"| N2["审计Buffer释放路径:<br/>clear()只重置position/limit,不释放native内存"]
    Q1 -->|"不确定"| N3["pmap -x PID观察anon块增长<br/>NMT Other(11+)/Internal(8)对比"]
    N1 --> Q2{"真泄漏还是配额小"}
    Q2 -->|"LEAK日志"| F1["按报告里的access record<br/>找未release的ByteBuf→修复"]
    Q2 -->|"无LEAK,水位合理"| F2["上调MaxDirectMemorySize<br/>或降低单buffer大小"]
```

**Netty 专项**：
- 泄漏检测级别：SIMPLE（默认，抽样 ~1%）→ ADVANCED → PARANOID（全量，只用于测试环境）；
- `ReferenceCountUtil.release(buf)` / try-with-resources 配套；池化内存 `PooledByteBufAllocator` 下漏 release 会占住 arena chunk；
- 排查工具：`PlatformDependent.usedDirectMemory()` 是 public static 方法、无需反射；Arthas 用 `ognl '@io.netty.util.internal.PlatformDependent@usedDirectMemory()'` 主动取值（`watch` 是拦截调用观测、无业务调用永无输出；`vmtool getInstances` 查不到静态方法）。

**方案速查**：真泄漏修 release 路径；容量不足调 `-XX:MaxDirectMemorySize=`实际需要值 并纳入 RSS 公式核算（见 10 章）；高频短命 buffer 可考虑改用堆内缓冲让 GC 管理（牺牲拷贝性能换安全）。

---

### 3.7 OutOfMemoryError: GC overhead limit exceeded

**含义**：JDK 自检发现「98% 时间在做 GC 却只收回不到 2% 的堆」，判定为无效空转主动抛错。本质是 **heap space 的前兆形态**——堆几乎全满且大多是活对象。

**处置**：
- 分析方向与 §3.2 完全一致（dump + MAT 找谁占着不放）；
- 不建议用 `-XX:-UseGCOverheadLimit` 关掉这个保护——那只会让服务在 FGC 风暴中僵持更久才死；
- 该检查由 Parallel GC 实现；传统 G1/ZGC **不会抛**这个 OOM（G1 直到 JDK-8212084 才补上，21.0.12/25.0.3 等回溯版本才有），别在 G1 上干等这个报错——同等语义的问题（回收收益趋零）表现为 FGC 频繁 + 停顿暴涨，按 06 章路径走。

---

### 3.8 OutOfMemoryError: Requested array size exceeds VM limit

**含义**：请求的数组长度超过 VM 硬限制（如 `Integer.MAX_VALUE - 2`）。特征：**不需要堆真有那么大空间就立刻报错**，是纯逻辑错误。

**处置**：查代码里数组长度计算——通常是 `int` 溢出、乘法越界、或对超大输入做 `new byte[totalLength]` 未校验。修复 = 加长度上限校验 + 改流式处理。这类 OOM 与内存配置无关，别去调堆。

---

### 3.9 其他 native 层 OOM 形态

| 报错形态 | 含义与处理 |
|---------|-----------|
| 进程消失 + hs_err_pid*.log | JVM crash（hs_err 头部见 SIGSEGV/SIGBUS 与 `Problematic frame`）：指向 libjvm.so 多为 JVM bug 或参数问题；指向第三方 .so（如 netty-native、压缩库、JNI）则查对应库版本兼容性。HotSpot 的 OOM reason 文案没有 `signal handler` 这类后缀，signal 信息属于 crash 而非 OOM，合并按本行处理 |
| `mmap failed ... Cannot allocate memory` | 地址空间/物理内存耗尽，32 位 JVM 大堆高发（迁移 64 位根治）|
| 容器内 exit 137 无任何 Java 报错 | 不是 JVM 抛的，是 Linux OOM Killer 干的——见 10 章 §10.3 |

hs_err 文件五步读法：①头部 error 信息 → ②`# Problematic frame`（哪个 so 出的事）→ ③Current thread（是不是编译/GC 线程）→ ④Memory 区域（是否 OOM 前兆）→ ⑤VM_Operation（正在做什么 VM 操作时死的）。

---

## 常见误区

| 误区 | 正确认知 |
|------|---------|
| 所有 OOM 都调大堆 | metaspace/thread/direct 三类与堆无关，方向错了白重启 |
| unable to create thread = 内存不够 | 更多是 ulimit/cgroup/pids 配置或线程失控，先数线程数 |
| 关闭 GCOverheadLimit 保护 | 保护在救你；关掉只是延后死亡且死得更难看 |
| Direct buffer 由 GC 完全管理 | 只在堆壳被 GC 时才释放 native；高频分配会先于 GC 超限 |
| OOM 了 dump 一定有 | 没配 HeapDumpOnOutOfMemoryError 就没有；OOM 时现场抓 dump 也常失败 |
| ExitOnOutOfMemoryError 很危险 | 容器编排时代恰恰相反：快速失败+重建优于僵尸进程硬撑；它是退出码 3 且不产 core/hs_err，可与 HeapDumpOnOOM 组合 |

---

## 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 七种 OOM 哪些调堆有用？** 先读后缀定器官：heap/GC overhead 调堆或可缓解容量型；Metaspace/CCS、thread、direct、array size 调堆无用（§3.1 分流表）。mmap failed 与 signal 类不是 OOM 后缀（§3.9）。
- **Q2 HeapDumpOnOutOfMemoryError 为何有时拿不到？** native 路径 OOM、磁盘/路径不可写、连环 OOM 被抢先 kill（§3.1）。追问：容器选 ExitOnOutOfMemoryError（退出码 3 干净退出、可与 dump 组合），Crash 产 core+hs_err 只适合疑难 native 证据。
- **Q3 Groovy 上线一周 Metaspace 报警？** jstat M 趋势→MAT/类统计看 GroovyClassLoader 与 Script 类数→脚本哈希缓存、Loader 用完关闭、MaxMetaspaceSize 封顶（§3.3、09 §9.3）。追问：每次编译生成新类挂新 Loader，Loader 不可达才整体回收。
- **Q4 unable to create new native thread 时堆很充足为何？** 线程耗 OS 资源（栈映射+task_struct），限于 ulimit/cgroup pids/pid_max，与堆无关（§3.5）。追问：Xss 调小容纳更多线程但更易 StackOverflow，先治理线程数再缩栈并压测。
- **Q5 Netty Direct buffer 报错却无 LEAK 日志？** SIMPLE 只抽样约 1%、检测在 GC 回收时才报、或只是瞬时峰值超限（§3.6、10 §10.5）。追问：临时升 advanced/paranoid（灰度）+ Arthas 查 usedDirectMemory 水位斜率；突刺型调上限+写入背压。
- **Q6 GC overhead limit 为何是 heap space 前兆？** GC 占比 >98% 且回收 <2% 即「堆里几乎全是活对象」，按 heap space 全流程处理、勿调参消音（§3.7）。

---
## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 读报错后缀 | OOM 七种病一个名字，后缀决定器官：堆/元/线程/直接内存/代码bug |
| 生产兜底四件套 | HeapDumpOnOOM + Path + ExitOnOOM + 监控告警，缺一不可 |
| heap space 三根因 | 泄漏(FGC不落)/容量不足(回落又满)/瞬时大对象(单笔巨大) |
| Metaspace 主因 | 动态类生成失控+ClassLoader 泄漏，类数量持续增长是铁证 |
| 假 OOM | unable to create native thread 与堆无关，先数线程查 ulimit/cgroup |
| Direct buffer 机制 | 堆壳 GC 时才放 native，分配快于 GC 即超限；Netty 开 leakDetection |
| GC overhead limit | 98%/2% 保护性报警=heap space 前兆，禁用保护等于掩耳盗铃 |
| array size 超限 | 纯 int 计算溢出 bug，与内存配置无关 |
| hs_err 五步读法 | 错误头→Problematic frame→线程→内存区→VM_Operation |


## 本章出处

- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- [JEP 416](https://openjdk.org/jeps/416)（Reimplement Core Reflection with Method Handles，JDK 18：反射重写，支撑 §3.3 反射膨胀条目）
- OpenJDK Bug Database（bugs.openjdk.org）中正文引用的 JDK- 编号条目
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

---

# 04 · 内存泄漏：判定、定位与经典模式

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. Java 有 GC 也有泄漏——泄漏的本质是「**仍然可达但不再使用**」的对象：GC 够得着（不是垃圾），业务用不上（白占内存）。
> 2. 判定标准不是「内存高」，而是 **FGC 后老年代不回落 + 多次 dump 对比持续单调上涨**。缓存类应用要区分「缓存增长」与「真泄漏」。
> 3. 定位黄金组合：MAT Leak Suspects 找嫌疑 → Dominator Tree 看 retained 排序 → Path to GC Roots (exclude weak/soft) 看引用链 → 落到具体代码字段。
> 4. 高频泄漏源 Top4：无界容器、ThreadLocal、监听器/回调未注销、ClassLoader 类元数据。

---

### 4.1 泄漏 vs 正常缓存 vs 容量不足

| 维度 | 内存泄漏 | 正常缓存膨胀 | 容量不足 |
|------|---------|-------------|---------|
| FGC 后老年代 | 不回落，阶梯上升 | 回落明显，随后再涨 | 能回落到较低水位 |
| dump 特征 | 少数对象支配巨量内存 | 缓存条目数≈业务键数量，合理分布 | 无异常大户，普遍偏多 |
| 增长曲线 | 单调递增，与流量无关 | 与业务量正相关后趋平 | 流量涨才出现 |
| 重启后 | 一段时间后复发 | 复发速度与流量相关 | 高负载即触发 |

**判定实验**：对疑似泄漏实例做「静置观察」——摘掉流量后老年代占用应逐步回落（缓存过期）或维持不变；如果连 Full GC 都拉不下来，基本实锤泄漏（活引用还在）。

---

### 4.2 泄漏定位标准流程

```mermaid
flowchart TD
    S["怀疑泄漏:FGC后O列不落"] --> A["取dump#1<br/>jcmd GC.heap_dump"]
    A --> B["间隔24h或一个业务周期<br/>取dump#2"]
    B --> C["MAT Histogram对比<br/>按retained排序找增长最快类"]
    C --> D["Dominator Tree确认<br/>谁支配了这些对象"]
    D --> E["Path to GC Roots<br/>exclude weak/soft/phantom"]
    E --> F{"引用链头是什么"}
    F -->|"静态集合/Map"| G1["无界容器模式→§4.3"]
    F -->|"ThreadLocal"| G2["线程复用脏entry→§4.3"]
    F -->|"Listener/Callback"| G3["注册未注销→§4.3"]
    F -->|"ClassLoader"| G4["类元数据泄漏→09章"]
    F -->|"第三方库内部"| G5["查已知bug+版本升级"]
```

操作细节：
- ⚠️ **dump 前置警告**：`GC.heap_dump` 默认先触发 Full GC（大堆停顿可达分钟级），文件已存在会失败（需 `-overwrite`/`-gz`），先确认磁盘/持久卷空间（容器 tmpfs 重启即失），dump 含敏感数据走合规传输；不想触发 FGC 用 `-all`（含垃圾对象、对比噪声大）。下面流程每一步取 dump 都适用此警告；
- dump 间隔选择：覆盖至少一个完整的业务周期（天级任务选 25h）；live dump 本身先 FGC、取到的已是回收后状态，不要再额外手动触发 FGC 叠加停顿；
- MAT 对比：Histogram 视图顶部下拉切换到第二个 dump → 右键 List objects 或直接看 `+/-` 增量列；
- 引用链判读：从可疑对象往上读，直到 GC Roots（线程栈局部变量 / 静态字段 / JNI 引用），**链上最后一个业务类字段就是修复点**。

---

### 4.3 经典泄漏模式（十类，非排名）

| # | 模式 | 典型代码特征 | 修复 |
|---|------|-------------|------|
| 1 | 无界静态集合当缓存 | `static Map<K,V> cache = new HashMap<>()` 只 put 不删 | Caffeine：maximumSize + expireAfterWrite |
| 2 | ThreadLocal 忘 remove | 线程池线程复用，value 常驻 | try-finally 里 remove；或阿里 TransmittableThreadLocal 规范用法 |
| 3 | 监听器/回调只注册不注销 | `addListener(this)` 无对应 remove | 生命周期对称管理（@PreDestroy 注销）|
| 4 | ClassLoader 泄漏 | 热部署/Groovy 动态生成新 loader | 复用 loader、显式 close（见 09 章） |
| 5 | 连接池/流未关闭 | 异常路径跳过 close | try-with-resources 全覆盖 |
| 6 | 自定义 equals/hashCode 缺失 | 对象放入 Map 后无法 get/remove（永远 miss） | 补齐两方法或改用不可变键 |
| 7 | 可变对象作 key 后被修改 | hashCode 变化导致 entry 成孤儿 | key 用不可变对象 |
| 8 | 子系统持有外部大对象 | Session/Context 里塞全量数据 | 只存标识，数据外置 Redis |
| 9 | 非堆内 native 资源 | DirectBuffer/JNI/ZipFile 未释放 | 显式 release/close（见 10 章） |
| 10 | 过期引用堆积 | 数组池化后不清尾元素（object pool） | 归还时清空槽位引用 |

**ThreadLocal 专项原理**：每个 Thread 内有 ThreadLocalMap，Entry 的 key 是 WeakReference 指向 ThreadLocal 对象，**value 是强引用**。GC 后 key 可能变 null 但 value 还挂着（stale entry）——线程不死则 value 永不回收。这就是「线程池 + ThreadLocal + 大对象 = 泄漏三兄弟」的机制根源：

```mermaid
flowchart LR
    T["Thread(线程池,长命)"] --> M["ThreadLocalMap"]
    M --> E["Entry"]
    E -.WeakReference.-> K["ThreadLocal对象<br/>可能被GC=null"]
    E -->|"强引用!"| V["Value大对象<br/>无法回收"]
    style V fill:#f96
```

---

### 4.4 MAT 实操速成

```bash
# ⚠️ 服务端抓 dump:默认先 FGC(大堆慎用),先 df -h 确认持久卷空间,文件已存在会失败
jcmd $PID GC.heap_dump /data/dump/app-$(date +%m%d).hprof
# 下载到分析机(MAT 侧 -Xmx ≥ dump×1.5,经验值);含敏感数据走合规通道
scp ... ; # 或走对象存储中转
```

**先分清四个概念**：**浅堆（shallow size）**是对象自身占的字节（对象头+字段，不含引用对象）；**深堆（retained size）**是回收该对象能连带释放的总量，即只经它可达的全部下游之和；**支配（dominance）**指 X 位于 GC Roots 到 Y 的每条可达路径上，删 X 则 Y 必被回收；**支配树**把每个对象挂到其最近支配者下，节点 retained size 即其子树深堆——泄漏分析以 retained 排序为准，浅堆最大者往往不是真凶。

MAT 四个视图的任务分工：

| 视图 | 回答的问题 | 用法要点 |
|------|-----------|---------|
| Overview → Leak Suspects | 「最可疑的泄漏点是哪？」 | 自动报告，先看 Problem Suspect 1/2 |
| Histogram | 「哪类对象最多/最大？」 | 按 Retained Heap 排序；右键 Merge Shortest Paths to GC Roots |
| Dominator Tree | 「谁占着内存不放？」 | 按 Retained 排序；展开树看它支配什么 |
| OQL | 「精确捞某类对象」 | `SELECT s FROM java.lang.String s WHERE s.@retainedHeapSize > 1048576` |

**Path to GC Roots 的选项语义**：`exclude weak/soft references` 是默认推荐——弱软引用随时可回收，不算泄漏根；勾上 include 反而会误导。若链头是 `Finalizer` 相关，转查 finalize 重载与 F-Queue 积压（优先 `jcmd $PID GC.finalizer_info`，旧式 `jmap -finalizerinfo $PID`）。

**两个 dump 对比实操**：MAT 主界面 → Open Heap Dump 选 dump#1 → Histogram → 顶部工具栏「Compare to another Heap Dump」选 dump#2 → 结果按 Objects 增量排序列出增长最快类。

---

### 4.5 运行时轻量排查手段（拿不到 dump 时）

```bash
# 直方图采样:每10分钟记一次Top20,观察哪些类单调增长
# ⚠️ 不要无限循环裸跑:设采样次数上限+日志轮转+进程存活检查,避免写爆磁盘/进程已重启还在采旧 PID
for i in $(seq 1 72); do kill -0 $PID 2>/dev/null || break; jmap -histo $PID | head -23 >> histo.log; sleep 600; done
# 分析:awk统计同名类的实例数随时间的变化趋势

# Arthas 在线查静态集合大小
sc -d com.app.CacheHolder          # 确认类来自哪个jar
vmtool --action getInstances --className com.app.CacheHolder --limit 5 \
       --express 'instances[0].cache.size()'   # Map 取条目数是 size() 方法;cache.size 会按 key 查找取不到(Caffeine 用 estimatedSize())
```

JFR 辅助：开启 OldObjectSample 事件（profile 档默认开）记录「长寿对象」的分配栈，直接回答「这批 8 小时没被回收的对象是在哪里创建的」——JMC 里 Old Object 视图按存活时长排序，比 dump 更早发现泄漏苗头。

---

### 4.6 常见误区

| 误区 | 正确认知 |
|------|---------|
| 内存高就是泄漏 | 先做 FGC 回落实验 + 曲线形态判断，缓存/容量问题很常见 |
| 用 jmap -histo:live 当监控 | 每次 live 都触发 Full GC，高频执行会自己制造 GC 风暴 |
| WeakHashMap 万无一失 | value 强引用 key 时形成环，照样泄漏；且无淘汰策略语义 |
| dump 分析只看最大对象 | 要看 retained（支配树），浅堆最大的往往不是真凶 |
| 泄漏一定在业务代码 | 第三方库 bug（连接池/序列化缓存）占比不低，结合版本 changelog 查 |
| 软引用缓存很安全 | 内存压力下才回收，堆没到阈值前一样无限堆积拖慢 GC |

---

## 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 有 GC 为何还泄漏？** 泄漏对象「可达但无用」，强引用链不断 GC 不回收（§4.1、§4.3）。追问：GC Roots 可达者永不回收；intern 字符串是 StringTable 弱引用、无强引用可 GC，不跟随 ClassLoader。
- **Q2 不重启怎么判断泄漏？** FGC 后老年代不回落、直方图 Top 类单调涨、Arthas 读嫌疑缓存 size，三者互证（§4.2、§4.5）。追问 dump 太大：服务端 MAT headless 只下报告、JFR OldObjectSample、gzip 分块（hprof 压缩比约 3~5 倍）。
- **Q3 ThreadLocal 为何泄漏？** Entry key 弱引用、value 强引用，线程池长命则 stale value 堆积，finally 里 remove（§4.3）。追问：InheritableThreadLocal 只在建线程时拷贝，池复用会拿到残留值，上下文传递用 TTL 并 wrap。
- **Q4 浅堆 vs 深堆？** retained=回收它能连带释放总量，泄漏以 retained 为准；支配=X 在 Y 的所有可达路径上（§4.4）。
- **Q5 Caffeine 为何防缓存泄漏、坑在哪？** 容量上限+W-TinyLFU+过期把风险收敛为配置；坑在 weigher 恒 0、loading 击穿、监控条目数（§4.3）。追问：weakKeys 改用身份相等，语义大变，多数场景用 expireAfter。
- **Q6 怀疑第三方 SDK 泄漏怎么举证？** dump 引用链链头在 SDK 包内→查其 issue/changelog→最小复现 demo→升级/替换后曲线恢复，四步带证据推动。

---
## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 泄漏本质 | 可达但不可用：GC 够得着、业务用不上 |
| 判定标准 | FGC 后 O 不落 + 双 dump 对比单调涨，二者同时成立才算 |
| 定位链路 | Leak Suspects→Dominator Tree→Path to GC Roots(exclude weak/soft) |
| Top 模式 | 无界容器/ThreadLocal/监听器/ClassLoader/流未关/坏 hashCode |
| ThreadLocal 机制 | key 弱 value 强，stale entry 随线程长命堆积，finally remove |
| MAT 对比法 | Histogram Compare to Heap Dump，增量排序锁定增长类 |
| 轻量替代 | histo 定时采样 + Arthas vmtool 读缓存 size + JFR OldObjectSample |
| Caffeine 防漏 | 上限+过期+淘汰把风险变配置问题；weigher=0 是隐形坑 |
| 举证第三方 | 引用链截图+issue 检索+最小复现+替换验证四步闭环 |


## 本章出处

- [Eclipse MAT 官方文档](https://eclipse.dev/mat/)
- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

---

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

---

# 06 · GC 问题定位与调优实战

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. GC 问题三大症状：**YGC 频繁**（分配速率问题）、**FGC 频繁**（老年代/元空间问题）、**单次停顿长**（大堆 Full GC / G1 混收 / Humongous）。先归类再调参，方向错全错。
> 2. 调优第一原则：**先看分配速率再看堆参数**——分配速率过高时任何收集器都救不了，治理对象创建才是根。
> 3. GC 日志是唯一事实：`-Xlog:gc*`（JDK9+）/ `-XX:+PrintGCDetails`（JDK8）必开，用 GCEasy/gcviewer 离线分析。
> 4. G1 调优先校准 `MaxGCPauseMillis` 与 Humongous；ZGC 调优先确认分代模式与并发线程数。不要一次改多个参数。

---

### 6.1 GC 问题定位总框架

```mermaid
flowchart TD
    S["GC 告警/停顿毛刺"] --> L["第一步:开/取GC日志<br/>-Xlog:gc*:file=gc.log:time,uptime,level,tags"]
    L --> A["jstat -gcutil 实时确认<br/>E/O/M/YGC/FGC 走势"]
    A --> Q{"主症状"}
    Q -->|"YGC频繁"| Y1["§6.2 分配速率路径"]
    Q -->|"FGC频繁"| Y2["§6.3 老年代路径"]
    Q -->|"单次停顿长"| Y3["§6.4 停顿构成分析"]
    Q -->|"G1特有"| Y4["§6.5 G1专项"]
    Y1 --> V["改后验证:同口径对比<br/>停顿分布/频率/吞吐"]
    Y2 --> V
    Y3 --> V
    Y4 --> V
```

日志格式速查（JDK9+ 统一日志）：

```bash
# 基础(生产常驻)
-Xlog:gc:file=/data/logs/gc.log:time,uptime:filecount=5,filesize=50m
# 详细(排查期)
-Xlog:gc*:file=/data/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=100m
# JDK8 对应
-XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:/data/logs/gc.log \
-XX:+UseGCLogFileRotation -XX:NumberOfGCLogFiles=5 -XX:GCLogFileSize=50M
```

一条 YGC 日志的读法（示意格式，真实统一日志还带时间/GC(id) 等装饰器）：`Pause Young (Normal) (G1 Evacuation Pause) 2048M->256M(8192M) 45ms`——回收前占用→回收后占用（总堆）与停顿。注意 256M 是**回收后全堆占用（含老年代存活）**，既不是「真实工作集」也不是晋升量；晋升量看 `-Xlog:gc+heap` 的 Region 变化或年龄分布（`-Xlog:gc+age=trace`）。重点看停顿分布而非单次值。

---

### 6.2 YGC 频繁：分配速率问题

**判定**：jstat 观察 E 列从满到清的周期；计算分配速率 = Eden 大小 ÷ YGC 间隔。健康参考：普通服务 <1GB/s，超过说明有热点分配或流量突增。

```mermaid
flowchart TD
    S["YGC频繁"] --> Q1{"分配速率高吗"}
    Q1 -->|"是"| Q2{"合理业务量?"}
    Q2 -->|"是,就是流量大"| A1["加大Eden/新生代<br/>减少YGC频率"]
    Q2 -->|"否,异常热点"| A2["JFR Allocation采样/火焰图<br/>定位分配大户代码→治理"]
    Q1 -->|"否,YGC间隔短但Eden没满"| Q3{"Survivor/Old异常?"}
    Q3 -->|"晋升过快"| A3["§6.3 提前晋升路径"]
    Q3 -->|"元空间触发FGC连带"| A4["转09章"]
```

高频分配热点代码模式（火焰图上常见平顶）：

| 模式 | 例 | 治理 |
|------|-----|------|
| 循环内拼接 | `+=` 字符串循环拼接 | StringBuilder 预分配 |
| 日志滥用 | 高频 debug 未判级别直接拼参 | 占位符 `{}` + isDebugEnabled |
| 序列化反复构造 | 每次 RPC new ObjectMapper | 静态复用（它线程安全） |
| 包装类装箱 | Long/Integer 大量自动装箱循环 | 改原生类型流/局部变量 |
| 正则每次编译 | `str.matches()` 隐式 Pattern.compile | Pattern 预编译 static |
| 流式中间集合 | stream 多次 map 产生中间容器 | 合并转换步骤 |

**方案**：
1. 治理热点（根治，优先）；
2. 加大新生代：Parallel 等静态分代用 `-Xmn`；**G1 不要用 `-Xmn`**（固定 young 区、基本禁用停顿目标控制，Oracle G1 指南明确劝阻），应划 `G1NewSizePercent`/`G1MaxNewSizePercent`（默认 5/60）或放宽 pause 目标让 G1 自动扩 young——注意新生代过大拉长单次 YGC 复制时间，需看单次停顿是否可接受；
3. Survivor 不足导致「复制多次才死」的对象过早晋升 → 见 §6.3。

---

### 6.3 FGC 频繁：老年代与元空间问题

**判定**：jstat O 列高位、FGC 计数持续增长；每次 FGC 后 O 回落程度决定方向。

> ⚠️ 本节走到取 dump 时：`GC.heap_dump` 默认先 Full GC（大堆慎用）、先确认磁盘/持久卷、dump 含敏感数据走合规通道，详见 04 章 §4.2 警告。

```mermaid
flowchart TD
    S["FGC频繁"] --> Q1{"FGC后O列回落吗"}
    Q1 -->|"不落,阶梯涨"| A1["泄漏→04章流程<br/>dump对比定位"]
    Q1 -->|"回落后很快再满"| Q2{"M列也高?"}
    Q2 -->|"是"| A2["元空间触顶连带FGC<br/>→09章 查类加载"]
    Q2 -->|"否"| Q3{"有System.gc()调用?"}
    Q3 -->|"RMI/JNI/代码显式"| A3["先查调用来源<br/>再考虑DisableExplicitGC"]
    Q3 -->|"无"| A4["老年代容量不足或晋升过快"]
    A4 --> Q4{"晋升速率高?"}
    Q4 -->|"YGC后O增量异常大"| A5["提前晋升:Survivor不足/大对象<br/>调Survivor区或治理大对象"]
    Q4 -->|"正常但堆小"| A6["扩堆/扩实例(容量型)"]
```

**提前晋升（premature promotion）识别**：YGC 后老年代增量长期偏高（看 `-Xlog:gc+heap` 的 Region 变化，不要把日志 `->XXXM` 的回收后全堆占用当晋升量），且 YGC 间隔规律性变短——Survivor 太小装不下存活对象，被迫挤进老年代。验证年龄分布：JDK8 用 `-XX:+PrintTenuringDistribution`，JDK9+ 等价物 `-Xlog:gc+age=trace`（旧参数带进新 JDK 启动会失败）。

**System.gc() 排查**：GC cause 本就在 `-Xlog:gc` 的 info 行括号里（如 `Pause Full (System.gc())`），不需要额外开关；但日志**不含调用栈/调用来源**——定位调用方用 JFR 的 `jdk.SystemGC` 事件（带 stackTrace），或 Arthas watch 抓栈；RMI 定时触发、JNI 库、业务显式调用是三大常见源。注意：NIO 的 Bits.reserveMemory 在直接内存超限时也会主动 System.gc()（见 03 章 Direct buffer），此时 DisableExplicitGC 反而有害——需要配合 MaxDirectMemorySize 充足。

---

### 6.4 单次停顿长：停顿构成分析

停顿长的四类来源：

| 类型 | 特征 | 定位 |
|------|------|------|
| 真·Full GC | 日志明确 Full GC 字样 | 按 §6.3 查根因 |
| G1 Mixed GC 长 | Pause Young (Mixed) 停顿远超目标 | §6.5 CSet 过大 |
| Humongous 分配卡顿 | 日志 humongous allocation 相关 + 停顿尖刺同步 | §6.5 |
| 非 GC 停顿 | GC 正常但 STW 时间对不上 | 安全点问题(05章§5.3)/类加载/偏向锁撤销(仅 JDK14 及以前默认开启时；JDK15 起默认关 JEP374，JDK18 已移除) |

分析工具链：

```bash
# 离线分析(推荐):本地 gcviewer 等工具;⚠️ 上传第三方站点(如 gceasy.io)前评估合规——
# GC 日志含路径/类名/堆信息,生产日志默认不要外传
# 关注:停顿分布(P99/P999) 而非平均值;Promotion 速率;FGC 原因分布
# JFR 补充:看每阶段耗时构成
jfr print --events jdk.GarbageCollection rec.jfr | head -50
```

**停顿预算思维**：SLA 要求 P99 < 200ms 时，单次 GC 停顿应 <50ms 且频率可控。把「停顿×频率」算成每天的总 STW 预算，超了才动手，避免过度调优。

**swap 专项**：停顿异常长（秒级）且 CPU 低时查 swap：`vmstat` si/so 列持续非零 = 内存页被换出，GC 扫描时缺页重试。处理：关 swap（生产 JVM 标配 `vm.swappiness=1`）或降内存占用。

---

### 6.5 G1 专项调优

G1 调优先回答三个问题。

**① 停顿目标合理吗？**
MaxGCPauseMillis 是**软目标**（G1 尽量凑、凑不到就超，不是硬约束）：设太小 → young 区被压小 → YGC 频率暴涨 → 吞吐崩塌。校准方法：从默认 200ms 出发，观察真实停顿分布，逐步收紧到「90% 达标」的水平，不追求 100%。

**② Humongous 泛滥吗？**

```mermaid
flowchart LR
    H["humongous分配"] --> I["检查日志:Humongous regions占比"]
    I -->|"高"| J1["业务侧:大对象切片<br/>分页查询/流式导出"]
    I -->|"中等偏大对象多"| J2["调G1HeapRegionSize<br/>让最大常规对象<Region一半"]
    J2 --> K["观察:Mixed回收效率回升<br/>to-space exhausted消失"]
```

日志证据：`Pre Evacuate Collection Set` 阶段耗时高（G1 统一日志原文是 Evacuate，按 Evacuation 去 grep 会搜空）、`Humongous regions: X->Y` 数量大、to-space exhausted 出现即告警级事件。

**③ 并发周期跟得上吗？**
IHOP 自适应（JDK9+ 默认开启 `-XX:+G1UseAdaptiveIHOP`）一般不用手动设；若并发标记期间老年代增速超过标记速度，会 to-space exhausted → Full GC。手段：降低分配/晋升速率（治本）、预留更多堆余量、极端时手动下调 InitiatingHeapOccupancyPercent 提前启动并发周期——注意自适应开启时手动值只作初始值，要固定须加 `-XX:-G1UseAdaptiveIHOP`，否则照做无效。以上参数均需重启生效（非运行时可调）。

**G1 参数速查表**：

| 参数 | 默认 | 说明 |
|------|------|------|
| MaxGCPauseMillis | 200ms | 停顿目标，过小适得其反 |
| G1HeapRegionSize | 自动(~2048份取2^n) | 手动设需评估最大对象 |
| InitiatingHeapOccupancyPercent | 45(初始值,JDK9+自适应) | 老年代容量占用阈值(官方定义;JDK8 旧文档整堆口径勿混用);固定须 -XX:-G1UseAdaptiveIHOP |
| G1NewSizePercent / G1MaxNewSizePercent | 5 / 60 | G1 新生代占比下限/上限(G1 不用 -Xmn) |
| G1ReservePercent | 10 | 预留防 to-space exhausted |
| ConcGCThreads | 自动 | 并发标记线程数 |
| G1MixedGCCountTarget | 8 | 一轮混收拆几次 |
| G1HeapWastePercent | 5 | 可浪费比例,低于则停止混收 |

---

### 6.6 ZGC 专项要点

- **确认分代模式**：JDK21 的分代 ZGC 仍需显式 `-XX:+ZGenerational`（JEP 439，该版本默认还是非分代）；JDK23 起分代成为默认且该参数废弃（JEP 474，JDK24+ 移除非分代，见 [13 章附录](13-appendix-references.md)）；JDK17 只有非分代版本，吞吐损失明显；
- 关键参数少而精：JDK21 用 `-XX:+UseZGC -XX:+ZGenerational`，JDK23+ 只需 `-XX:+UseZGC`；堆给足——ZGC 以空间换延迟，建议 Xmx 为工作集 2~3 倍；
- 停顿仍偶发毫秒级时的排查点：`-Xlog:gc*` 看 `Pause Mark Start/End`、`Pause Relocate Start` 三段耗时；Load Barrier 开销体现在用户线程变慢而非停顿数字里；
- 容器内注意 ZGC 的元数据内存会让 RSS 显著高于 Xmx，RSS 公式要放大预估（见 10 章）。

---

### 6.7 调优案例模板（照此复盘）

> **背景**：网关服务 8C16G，JDK17 G1，Xmx8g。高峰期 P999 从 80ms 劣化到 800ms。
> **定位**：GC 日志显示 Pause Young (Mixed) 单次 300ms+；Humongous regions 高峰 400+；业务侧有大报文 JSON 解析。
> **动作**：①大报文改流式解析（根治分配源头）；②RegionSize 保持自动，观察 humongous 降到 <50。（注：把 pause 目标从 200 收紧到 100 会让 G1 缩小 young 区、YGC 更频繁，通常不是 Mixed 停顿的解法，不要把改善归因于它。）
> **结果**：P999 回落到 120ms；Mixed GC 停顿 P99 45ms。
> **教训**：先治分配再调参数；每次只改一个变量并观察一个完整高峰周期。

---

## 常见误区

| 误区 | 正确认知 |
|------|---------|
| 上来就换 ZGC 解决一切 | 分配速率过高时 ZGC 也救不了；先治热点再谈收集器 |
| MaxGCPauseMillis 设越小越好 | 过小→新生代压缩→YGC 暴涨→吞吐崩塌，反向操作 |
| 只看平均停顿 | 决定用户体验的是 P999 与毛刺，必须看分布 |
| DisableExplicitGC 万能 | 会害死 NIO 直接内存回收路径，先查 System.gc() 来源 |
| 新生代越大越好 | 复制时间随存活量涨，YGC 停顿同步变长，需平衡 |
| 调优一次改多个参数 | 无法归因；单变量原则+完整周期观察 |
| FGC 少就万事大吉 | 单次秒级 FGC 比频繁 50ms 更伤 SLA，看总停顿预算 |

---

## 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 YGC 每分钟 30 次怎么优化？** 先算分配速率分清流量增长还是异常热点，热点用 JFR/火焰图锁定，再校准 Eden（§6.2）。追问加大新生代 YGC 变慢：扫描/卡表与 Survivor 复制成本上升，目标是「频率×单次成本」最小。
- **Q2 FGC 频繁但无泄漏大户？** 逐一排除元空间触顶、System.gc()、提前晋升、容量不足、humongous/碎片（§6.3）。追问 DisableExplicitGC 风险：断 DirectByteBuffer 的 System.gc() 兜底，权威讲解见 10 §10.5。
- **Q3 G1 to-space exhausted 怎么处理？** 疏散预留耗尽升级 FGC；治 humongous、并发标记滞后、上调 G1ReservePercent（默认 10%）（§6.5）。追问：ReservePercent 是疏散应急缓冲，扩大它以常态可用堆变小为代价。
- **Q4 停顿是 GC 还是别的卡顿？** 对齐慢请求、GC 停顿、STW 总时长三时间轴，解释不了的长尾查安全点/偏向锁撤销/反优化（§6.4）。追问：`-Xlog:safepoint` + JFR `jdk.SafepointBegin/Wait`，cause 在 `-Xlog:gc` 行括号里。
- **Q5 新服务 GC 基线与指标？** Xms=Xmx、G1+MaxGCPauseMillis=200、GC 日志轮转、OOM dump、容器基线见 12 章；指标看停顿分位数/YGC 间隔/晋升速率/FGC 归因（§6.1、§6.7）。追问升级 JDK 信号：需新特性、已知 GC bug 修复在新版、同硬件基准显著更高，升级前压测停顿分布。
- **Q6 ZGC 为何堆给工作集 2~3 倍？** 并发整理新旧对象共存+浮动垃圾，堆不足触发 Allocation Stall（§6.6）；空间冗余是「先复制后清源」的安全边际。

---
## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 三大症状归类 | YGC 频繁=分配率；FGC 频繁=老年代/元空间；单次长=Full/混收/Humongous |
| 分配速率公式 | Eden÷YGC间隔；先治热点再调堆，方向不能反 |
| 提前晋升信号 | YGC 后 O 跳升大；Survivor 不足或动态年龄判定所致 |
| System.gc() 三源 | 业务显式/RMI/JNI+NIO 直接内存兜底，禁用前先查来源 |
| 停顿预算法 | SLA 反推单次停顿上限与每日总 STW 预算，超了才动 |
| G1 停顿目标 | 过小适得其反；从 200 出发按真实分布逐步收紧 |
| to-space exhausted | 疏散空间枯竭→退化 Full GC；治 humongous+提预留 |
| swap 干扰 | si/so 非零=缺页拖慢 GC；swappiness=1 或关 swap |
| ZGC 空间换延迟 | 堆=工作集 2~3 倍；不足触发 Allocation Stall |
| 单变量原则 | 一次只改一个参数，观察一个完整业务周期再迭代 |


## 本章出处

- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- [JEP 374](https://openjdk.org/jeps/374)、[JEP 439](https://openjdk.org/jeps/439)、[JEP 474](https://openjdk.org/jeps/474)
- [GCEasy](https://gceasy.io/)（GC 日志分析工具，上传日志前注意合规，见正文警告）
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

---

# 07 · CPU 飙高：定位四步法与高频根因

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. 先分清 `us`（应用+GC，含用户态自旋 CAS/pause）/`sy`（内核：系统调用/futex 唤醒/上下文切换）/`wa`（IO 等待）：us 高走「top -Hp → printf 十六进制 → jstack 对号」标准链路；sy 高查上下文切换与系统调用。
> 2. jstack 单帧不可信——线程栈时刻在变，**三连拍（间隔 5s）对比**或直接 async-profiler 火焰图才有统计意义。
> 3. CPU 高但业务线程都 WAITING？大概率是 GC 线程在烧 CPU，转 GC 排查路径（06 章）。
> 4. 高频根因 Top4：正则灾难回溯、循环失控/死循环、序列化热点、GC 自身。容器里还要先排除 CPU throttle 假象（10 章）。

---

### 7.1 定位总流程

```mermaid
flowchart TD
    S["CPU告警/top显示java进程高"] --> Q0{"宿主机还是容器"}
    Q0 -->|"容器"| C0["先看cpu.stat是否throttled<br/>→10章排除限流假象"]
    Q0 -->|"宿主机"| Q1{"top里us还是sy高"}
    Q1 -->|"us高"| A1["top -Hp PID 找最忙TID"]
    A1 --> A2["printf '%x' TID 转十六进制"]
    A2 --> A3["jstack -l PID 三连拍<br/>grep nid=0x??? 定位线程栈"]
    A3 --> Q2{"栈顶是什么"}
    Q2 -->|"GC线程名/GCWorker"| G1["转06章 GC路径"]
    Q2 -->|"正则/java.util.regex"| R1["§7.3 正则回溯"]
    Q2 -->|"业务循环"| R2["§7.4 循环/算法问题"]
    Q2 -->|"序列化/JSON"| R3["§7.5 序列化热点"]
    Q2 -->|"栈每次都不同"| F1["async-profiler火焰图"]
    Q1 -->|"sy高"| B1["vmstat/pidstat -w<br/>看cs上下文切换"]
```

标准四步法命令（背下来）：

```bash
# ① 找到进程内最忙的线程(⚠️ top 首帧 %CPU 是自启动以来平均值,会抓到历史最忙线程;
#    用 -d 1 -n 2 取第二帧;vmstat/pidstat/mpstat 首行同理,丢弃首行)
top -b -H -p $PID -d 1 -n 2     # 看第二帧,记录 %CPU 最高的 TID（如 21781）
# ② TID 转十六进制
printf '%x\n' 21781              # 输出 5515
# ③ 线程 dump 里对号（连抓 3 次，间隔 5 秒）
for i in 1 2 3; do jstack -l $PID > /tmp/jstack-$i.txt; sleep 5; done
grep -A 30 'nid=0x5515' /tmp/jstack-*.txt
# ④ 一条龙替代方案(Arthas)
thread -n 3                      # 直接列出最忙 3 个线程及栈
```

读栈要点：`nid=0x…` 后面的十六进制就是 native 线程 id（即 top -Hp 的 TID）；栈顶前 5 行决定性质（`socketRead0`=等网络、`unsafe.park`=等锁/条件、正则/循环/编译=真在算）。

---

### 7.2 us 高：按栈顶分流

| 栈顶特征 | 病因 | 转向 |
|---------|------|------|
| `java.util.regex.Pattern$…match/matcher` | 正则灾难回溯 | §7.3 |
| 业务方法自身/明显循环调用链 | 死循环或算法复杂度爆炸 | §7.4 |
| `ObjectMapper.serialize`/JSON/XML 相关 | 大报文高频序列化 | §7.5 |
| `GCTaskThread`/`GC Thread#N`/`VM Thread` | GC 在烧 CPU | 06 章 |
| `C2 CompilerThread` 占满 | JIT 编译风暴（大量新类热编译） | 02 章 CodeCache |
| 每次 dump 栈都在变 | 热点分散/极短方法 | async-profiler（01 章 §1.8） |

---

### 7.3 正则灾难回溯：最高频的「一行代码打挂服务」

**原理**：NFA 引擎对 `a+` 这类贪婪量词做回溯试探，形如 `(a+)+$`、`(\w+\s?)*$` 的嵌套量词在「接近匹配但最终失败」的输入上产生指数级回溯路径——O(2^n)，一个 30 字符的恶意串就能烧满一个核数分钟。

```mermaid
flowchart LR
    IN["输入串aaaaaaaaaaaaaaaaX"] --> RE["正则 (a+)+$"]
    RE --> T1["尝试多种a分组组合<br/>指数级回溯"]
    T1 --> FAIL["末尾X匹配失败<br/>回溯全部路径"]
    FAIL --> CPU["单线程100%持续分钟级"]
```

**定位特征**：栈顶反复出现在 `java.util.regex` 包；CPU 只有个别线程 100%（每个卡死的请求占一个线程）；流量中混入特定格式的字符串后爆发。

**解决**：

| 层次 | 手段 |
|------|------|
| 根治 | 改写正则消除嵌套量词（`(a+)+`→`a+`）；能用 `String` 方法不用正则 |
| 防护 | 输入长度上限校验；对用户可控输入的正则白名单化 |
| 兜底 | 线程池隔离正则密集操作（注意：`Matcher` 不响应 interrupt，Future 超时停不掉回溯线程，只能隔离/限流、不能靠超时熔断回收该线程） |
| 升级 | JDK 支持原子组 `(?>...)` 与占有量词 `a++`（JDK 1.4 起），可阻止交还字符；用户可控输入仍可考虑 RE2J 等线性引擎 |

经典危险模式清单：`(a+)+`、`([a-zA-Z]+)*`、`(a|a)*`、`(.*a){20}`。写正则记住两条：嵌套量词是雷，交替分支里的重复量词也是雷。

---

### 7.4 死循环与算法复杂度爆炸

常见形态：

1. **显式死循环**：while 条件依赖外部状态未更新（如等标志位但没 volatile，读到旧值永不退出）；
2. **隐式死循环**：迭代器误用（在遍历中 add 导致一直追不上）、自旋 CAS 重试失败无限循环；
3. **复杂度爆炸**：数据量从千涨到百万后，O(n²) 的双重循环/嵌套查询从 10ms 变成小时级——代码没改，「数据改了行为」；
4. **递归无出口**：配合 StackOverflowError 或被 catch 后继续跑。

**定位**：三连拍栈完全相同 = 死循环实锤，栈顶即案发现场；三连拍栈不同但都集中在同一个类的不同行 = 复杂度爆炸（在正常干活，只是干不完）。后者用 async-profiler 火焰图确认宽火苗的具体函数，再评估数据量增长曲线。

**解决**：循环加边界与超时；共享可变状态用并发工具（CountDownLatch/CyclicBarrier）替代自旋；慢算法加缓存/索引/分批；给批量接口加最大处理量保护。

---

### 7.5 序列化与反射热点

特征：火焰图宽火苗落在 Jackson/Kotlinx/Fastjson/Gson 的序列化方法、或 `Class.newInstance`/`Method.invoke` 反射链。

高频场景：
- 网关/聚合层对大 JSON 反复序列化反序列化（同一份报文转换多次）；
- 日志框架对大对象做无谓 toString/JSON 化（日志序列化比业务还忙）；
- 反射高频调用未走 LambdaMetafactory/MethodHandle；
- 每次请求 new ObjectMapper（它创建开销大且应复用，线程安全）。

解决方向：减少转换次数（一次解析处处使用）、复用 Mapper、大对象日志脱敏摘要化、反射改 MethodHandle/LambdaMetafactory、必要时换高性能序列化（protobuf 类二进制）。

---

### 7.6 sy 高与上下文切换

`sy` 高说明内核在忙：系统调用密集、futex 唤醒、上下文切换风暴。注意用户态自旋（CAS/pause）计 `us` 不计 `sy`，不要把锁自旋归到 sy 分支。

```bash
vmstat 1                 # cs列:上下文切换次数;in列:中断(首行是自启动平均,丢弃)
pidstat -w -p $PID 1     # 进程级 voluntary/nonvoluntary switches(首行同理丢弃)
mpstat -P ALL 1          # 各核%sys分布,判断是否单核被打爆(首行同理丢弃)
perf top -p $PID         # 内核符号占比(需权限)
```

Java 侧常见根因：
- **大量线程阻塞唤醒**：连接池/锁竞争激烈，park/unpark 频繁——表现为 cs 数十万/秒，jstack 见大量 WAITING/BLOCKED（转 08 章）；
- **io 密集小包读写**：未用缓冲流，每字节一次 syscall；
- **`wa`（iowait）高而 us/sy 不高**：不是 CPU 问题，是磁盘 IO 等待——load 含 D 状态线程会虚高。转 [15 章 · 磁盘 IO 与文件描述符](15-disk-io-fd.md) 用 `iostat -xz 1` 看 await/%util 定性（丢弃首行），不要在本章路径里加线程/加核。
- **Netty/NIO epoll 空转 bug**：老版本 JDK 的 epoll 空轮询问题（select 一直立即返回），特征是单核 100% 且栈顶在 epoll 等待帧（JDK8 为 `sun.nio.ch.EPollArrayWrapper.epollWait`，新版为 `sun.nio.ch.EPoll.wait`；不存在 `EPollArrayWait` 这个类，照抄 grep 搜不到）——升级 JDK，并靠 Netty 的 Selector 自动重建止血（见 Q4）。

---

## 常见误区

| 误区 | 正确认知 |
|------|---------|
| load average 高 = CPU 问题 | Linux load 含 D 状态（IO 等待）线程，先看 us/sy/wa 分解再定性 |
| jstack 抓一帧就下结论 | 单帧是彩票；三连拍一致才可信，不一致上 profiler |
| RUNNABLE 就是在烧 CPU | socketRead0 等 native 等待也标 RUNNABLE，看栈顶定性 |
| CPU 高一定是代码慢 | GC 线程、JIT 编译线程、epoll 空转都不是「你的代码」 |
| 容器 CPU 打满=应用故障 | 可能是 cgroup quota 太低导致 throttling 假象（10 章）|
| 正则只在小输入上用就安全 | 回溯复杂度看内容形态不看长度直觉；20 字符恶意串即可打挂 |

---

## 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 CPU 100% 完整步骤？** 分 us/sy→top -H 找 TID 转十六进制→jstack 三连拍按 nid 定性→不定则火焰图（§7.1）。追问偶发：告警联动秒级快照、JFR 常驻回放、async-profiler 定期采样落盘翻时间片。
- **Q2 嵌套量词为何指数回溯？** `(a+)+` 枚举全部分组切分，失败输入试完 2^n 路径（§7.3）；改法消嵌套、占有量词/原子组、RE2J。追问：JDK 无全局回溯步数开关，靠输入校验/超时隔离/评审清单防 ReDoS。
- **Q3 CPU 高但业务线程全 WAITING？** 消耗者在 JVM 自身线程（GC/JIT/VM Thread）或 JNI native 计算（§7.2）。追问确认 GC：top -H 线程名、jstat 计数狂跳、GC 日志对齐，治内存而非 CPU。
- **Q4 epoll 空轮询 bug？** 事件丢失后 select 立即返回 0 空转、单核 100%、栈顶 epoll 等待帧（§7.2）；升级 JDK、Netty Selector 自动重建止血，`noKeySetOptimization` 设 false 是空操作。追问只在部分机器：与内核/epoll 实现/连接 churn 负载相关。
- **Q5 火焰图怎么看？** 横轴采样占比（字母序合并、无时间含义），纵轴栈深（底部 caller、向上 callee、平顶是热点）（01 §1.8）。追问颜色无语义、只是视觉分隔，宽度才携带信息。
- **Q6 上下文切换多少异常、怎么降？** 单机数十万/秒基本异常；降线程数、缩锁粒度、批处理减唤醒、绑核（§7.6）。追问：voluntary 多查锁/IO，nonvoluntary 多查 CPU 配额与线程超额。

---
## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| us/sy/wa 三分 | us 查应用、GC 与用户态自旋；sy 查系统调用/futex/上下文切换；wa 查 IO |
| 标准四步 | top -Hp → printf 十六进制 → jstack 对号 → 栈顶定性 |
| 三连拍原则 | 栈时刻在变，间隔 5s 三次一致才算实锤，否则上火焰图 |
| ReDoS | 嵌套量词指数回溯；possessive/原子组/RE2J 防御 |
| 死循环 vs 复杂度 | 三连拍同栈=死循环；异栈同类=数据量引爆 O(n²) |
| GC 假象 | 业务全 WAITING 而 CPU 满=JVM 自身线程，先查 jstat |
| epoll 空转 | 单核满+epollWait 栈顶+Selector 异常，升级 JDK/Netty |
| cs 异常阈值 | 数十万/秒必查；voluntary 查锁 IO，nonvoluntary 查配额 |
| 容器前提 | 先排除 cgroup throttling 再进应用排查（10 章） |


## 本章出处

- [async-profiler](https://github.com/async-profiler/async-profiler)
- [Arthas 官方文档](https://arthas.aliyun.com/)
- Linux man-pages：top/pidstat/vmstat（man7.org）
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

---

# 08 · 线程与锁问题：死锁、线程池与假死全解

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. 线程类问题的第一现场是**线程 dump 三连拍**（间隔 5 秒连抓 3 次）：单帧是照片，三连拍才是录像，看的是**状态演化**而不是快照。
> 2. Java 线程状态只有 6 种。`BLOCKED` 密集=锁竞争；`WAITING on condition`=等资源（连接池/队列/下游）；栈顶 `socketRead0` 却标 RUNNABLE=在等 IO，不是真在跑。
> 3. **死锁**：jstack 尾部会自动检测并打印 `Found one Java-level deadlock`（含 synchronized 与 ReentrantLock）；修复靠破坏四条件之一，最常用**全局锁排序**。
> 4. **线程池打满**三步查：看池参数 → 看队列是否有界 → 看 worker 线程栈顶卡在哪。`Executors.newFixedThreadPool` 的无界队列和 `newCachedThreadPool` 的无限线程是两大经典事故源。
> 5. **线程暴涨**：先按线程名统计分布找来源，再查 ulimit/内核上限/栈内存三道闸；`unable to create new native thread` 不是堆 OOM，别去加 `-Xmx`。
> 6. **服务假死**=进程活着、端口通着、就是不干活。本质几乎都是「所有工作线程被同一件事挂住」——按栈顶等待目标分流即可。

---

### 8.1 背景原理：线程状态机与锁的实现

**六种 JVM 线程状态**（`java.lang.Thread.State`，注意它不是操作系统线程状态）：

```mermaid
flowchart TD
    NEW["NEW<br/>new Thread() 未 start"] --> RUNNABLE["RUNNABLE<br/>可运行(含等IO/等CPU)"]
    RUNNABLE --> BLOCKED["BLOCKED<br/>进不去synchronized块"]
    BLOCKED -->|"获得monitor"| RUNNABLE
    RUNNABLE --> WAITING["WAITING<br/>wait()/join()/park()"]
    WAITING -->|"notify/unpark"| RUNNABLE
    RUNNABLE --> TIMED["TIMED_WAITING<br/>sleep(n)/wait(n)/parkNanos"]
    TIMED -->|"超时或唤醒"| RUNNABLE
    RUNNABLE --> TERM["TERMINATED<br/>run()结束"]
```

关键认知：**RUNNABLE ≠ 在烧 CPU**。JVM 层面只要线程「能跑」就是 RUNNABLE，底层卡在 `socketRead0`（等网络）、`epollWait`（等事件）时依然标 RUNNABLE。判断真实行为要看**栈顶帧**，这也是 07 章「栈顶定性」原则的由来。反过来，OS 层面的 `TASK_INTERRUPTIBLE`（等 IO 的睡眠态）在 jstack 里可能对应多种 Java 状态。

**锁的两套实现**：

| 维度 | synchronized（monitor） | ReentrantLock（AQS） |
|------|------------------------|---------------------|
| 实现 | JVM 内置，字节码 monitorenter/exit | Java 代码，AQS CLH 队列 + CAS + LockSupport.park |
| 状态表现 | BLOCKED（等 monitor entry） | WAITING（park，dump 里显示 `parking to wait for <AQS>`） |
| 高级能力 | 无 | 可中断、超时 `tryLock`、公平锁、多 Condition |
| 性能 | JDK6 后锁升级优化，差距极小 | 复杂场景略优且可控 |
| 死锁检测 | jstack 自动识别 | `jstack -l` 输出 `Locked ownable synchronizers` 后同样能识别（不带 -l 看不到持有者） |
| 选型建议 | 默认首选，简单够用 | 需要超时/中断/公平性时才用 |

synchronized 的**锁升级路径**：无锁 → 偏向锁 → 轻量级锁（CAS 自旋）→ 重量级锁（OS mutex，线程真正阻塞）。注意：**偏向锁自 JDK 15 起默认禁用并废弃（JEP 374）**——维护成本高于收益，现代应用不要基于「偏向锁很快」做旧书知识答题。轻量级锁自旋失败前不会让线程休眠，自旋烧的是用户态 `us`；`sy` 高来自重量级阻塞的 futex 挂起/唤醒与上下文切换（呼应 07 章 §7.6）。

`Object.wait()` 与 `LockSupport.park()` 都等待唤醒，但**只有 wait 释放锁**：wait 必须持有 monitor 才能调用且会释放该 monitor；**park 不释放任何已持有的 monitor/ReentrantLock**、也不需要前置条件（所以 AQS 能用它构建任意同步器）——持锁 park 是假死排查的关键区别。

---

### 8.2 死锁：检测、定位与修复

**产生的四个必要条件**（同时成立才会死锁，破坏任何一个即可预防）：

1. **互斥**：资源一次只能一个线程占用；
2. **持有并等待**：拿着 A 去申请 B；
3. **不可剥夺**：不能强行抢走别人手里的锁；
4. **循环等待**：T1 持 A 等 B，T2 持 B 等 A，形成环。

**jstack 直接实锤**——dump 文件尾部：

```text
Found one Java-level deadlock:
=============================
"Thread-A":
  waiting to lock monitor 0x00007f... (object 0x000000076ab62208, a java.lang.Object),
  which is held by "Thread-B"
"Thread-B":
  waiting to lock monitor 0x00007f... (object 0x000000076ab621f8, a java.lang.Object),
  which is held by "Thread-A"

Java stack information for the threads listed above:
...
```

看到这段就不用再猜了：两把锁地址 + 两条线程名已经把环路写明白，对照业务代码改加锁顺序即可。**ReentrantLock 死锁同样能检出**：`jstack -l`（或 `jcmd $PID Thread.print -l`）会列出各线程 `Locked ownable synchronizers`（AQS 对象），据此还原环路；不带 `-l` 时该段不输出、持有者不可见。只 grep BLOCKED 也会漏掉全部 AQS 竞争（其状态是 WAITING parking）。但注意 jstack 只能检测「卡住的互等」，**活锁、饥饿、无限重试检测不了**。

**定位流程**：

```mermaid
flowchart TD
    S["接口批量超时/部分功能无响应"] --> A["jstack三连拍"]
    A --> B{"尾部有deadlock字样?"}
    B -->|"有"| C["读锁地址与线程环路<br/>定位到具体两个代码位置"]
    B -->|"没有"| D{"大量BLOCKED?"}
    D -->|"是"| E["不是死锁是竞争→8.5节"]
    D -->|"否"| F["转8.3线程池/8.6假死分流"]
    C --> G["止血:重启/摘除触发流量"]
    G --> H["根治:统一加锁顺序<br/>或tryLock超时+回退重试"]
```

**修复三板斧**（按优先级）：

| 手段 | 做法 | 适用 |
|------|------|------|
| 全局锁排序 | 所有代码路径按同一顺序获取多把锁（如按对象 hashCode/id 升序） | 多把锁交互的代码，治本 |
| tryLock 超时 | `lock.tryLock(1, SECONDS)` 拿不到就释放已有锁并退避重试 | 无法理清锁序的遗留代码 |
| 缩小锁范围 | 一个方法只拿一把锁，跨锁操作改为不可变数据传递 | 架构层面消灭「持锁再要锁」 |

数据库层的死锁（MySQL `Deadlock found when trying to get lock`）是另一套机制（行锁 + `innodb_deadlock_detect` 检测/回滚一方、等待超时由 `innodb_lock_wait_timeout` 控制），定位靠 `SHOW ENGINE INNODB STATUS` 的 LATEST DETECTED DEADLOCK 段，思路同源：也是「事务内按固定顺序访问行」。两类死锁经常并发出现——应用锁内嵌数据库事务时尤其危险。

---

### 8.3 线程池打满：队列堆积与拒绝策略

**ThreadPoolExecutor 任务投递规则**（面试高频，也是事故根源）：来任务先填 core 线程 → core 满了进**队列** → 队列满了才扩到 max 线程 → max 也满了执行**拒绝策略**。推论：**用了无界队列，max 和拒绝策略永远轮不到执行**——堆积只会无限增长直到 OOM 或响应退化成分钟级。

**症状识别**：接口整体变慢但 GC/CPU 正常；`queue.size()` 监控持续上涨；dump 里池 worker 线程全部 WAITING/RUNNABLE 卡在同一类调用上。

**定位分流**——抓 dump，看池线程栈顶在干什么：

| worker 线程栈顶特征 | 含义 | 转向 |
|--------------------|------|------|
| `socketRead0`（HTTP/DB client 内） | 下游变慢拖住所有任务 | 治下游：超时+熔断+隔离 |
| `parking to wait for` 连接池对象 | 连接池比线程池小，借不到连接 | §8.6 连接池配置 |
| 业务正常计算逻辑 | 流量涨了/任务变重，池真的不够 | 加线程或加节点 |
| `LinkedBlockingQueue.take` 而 active=0 | 消费者停了（如 shutdown 后又提交） | 查生命周期管理 |

**四大内置拒绝策略选型**：

| 策略 | 行为 | 坑 |
|------|------|-----|
| AbortPolicy（默认） | 抛 `RejectedExecutionException` | 上层没接住就是 500，但至少快速失败可见 |
| CallerRunsPolicy | 提交者自己执行 | 天然限流背压；**Web 容器场景是大坑**——Tomcat 工作线程亲自下场跑慢任务，整个容器吞吐塌方 |
| DiscardPolicy | 静默丢弃 | 出问题无感知，生产基本禁用 |
| DiscardOldestPolicy | 丢队首最老任务再重试 | 会丢「最早但可能是最重要」的任务 |

**工程实践要点**：

1. **手动 new ThreadPoolExecutor**，不用 `Executors` 快捷工厂：`newFixedThreadPool`/`newSingleThreadExecutor` 用的是 `LinkedBlockingQueue(Integer.MAX_VALUE)` 无界队列，`newCachedThreadPool` 的 max 是 `Integer.MAX_VALUE`——阿里 Java 规范明令禁止的原因；
2. 有界队列长度 ≈ 「可接受的秒级延迟 × 吞吐」，给监控留出告警窗口，而不是越大越好；
3. 运行时可调：`setCorePoolSize`/`setMaximumPoolSize` 即时生效（配合配置中心做动态线程池，如美团 DynamicTp 思路）；
4. 监控三指标必埋点：活跃线程数 `getActiveCount()`、队列深度 `getQueue().size()`、累计完成任务 `getCompletedTaskCount()`，Micrometer 有现成 `ExecutorServiceMetrics`；
5. 快速现场工具：Arthas `thread --state BLOCKED`、`thread -b`（找阻塞其他线程的锁持有者，不等于死锁检测、无死锁也会给结果）、`thread -n 3`（最忙线程）。

---

### 8.4 线程暴涨：从统计到根因

**先量化再定性**：

```bash
# JVM 视角线程数
jstack -l $PID | grep '^"' | wc -l
# OS 视角原生线程数（两者应接近，差值大说明 dump 不完整）
ls /proc/$PID/task | wc -l
# 按线程名前缀统计分布——暴涨来源一眼可见
jstack -l $PID | grep '^"' | sed 's/^"\(.*\)".*/\1/' \
  | sed -E 's/[0-9]+/-/g' | sort | uniq -c | sort -rn | head -20
# 归一化全部数字段(pool-1-thread-2→pool---thread--);只剥尾部数字时中间的池编号会让归并失效
```

**按分布对号入座**：

| 分布特征 | 根因 | 处理 |
|---------|------|------|
| `pool-N-thread-M` 几千个 | 每次 new 一个池用完不关（最常见：在循环/请求里 `Executors.newXxx()`） | 改为单例池；排查代码中所有 Executors 调用点 |
| `Timer-N` 大量 | 每个 new Timer() 起一个线程且 Timer 单线程易堆积 | 换 ScheduledExecutorService |
| 同名业务线程重复 | 自建 ThreadFactory 无编号或库 bug 反复创建 | 加编号+监控告警 |
| `NioProcessor`/`xNIO-N` 类 | Netty/XNIO 配置错（每请求建 worker） | 核对框架线程模型 |
| 总数不高但仍 OOM | 不是数量问题，是栈内存总量大 | 见下「三道闸」 |

**`unable to create new native thread` 的三道闸**（报错时逐道检查）：

1. **JVM 层**：`-Xss` 线程栈预留——每个线程默认 1MB 栈，1000 线程 ≈ 1GB 非堆内存（总预留还要看「线程数×单栈」与元空间等叠加）。降 `-Xss256k~512k` 是治标扩容手段；
2. **OS 层**：`ulimit -u`（max user processes）、`/etc/security/limits.conf`；容器里还要看 pids cgroup 上限（先 `cat /proc/$PID/cgroup` 定位路径再读该目录 `pids.max`；v2 为 `<cgroup路径>/pids.max`，v1 才是 `/sys/fs/cgroup/pids/pids.max`）；
3. **物理层**：`vm.max_map_count`（每线程约占 2 个 memory map）与真实内存余量。

> 关键认知：这个 OOM 与堆大小无关，**加 `-Xmx` 反而挤占 native 内存让它更容易触发**。正确方向是「查谁创建了不该有的线程」+ 必要时调小 `-Xss`/放宽 ulimit。

**预防**：线程创建全部收口到统一池管理（如 Spring 的 `ThreadPoolTaskExecutor` bean）；上线前 code review 强制检查 `new Thread(`/`Executors.new` 出现位置；监控埋线程总数告警（如 >800 报警）。

---

### 8.5 锁竞争热点：BLOCKED 风暴

死锁是「全停」，锁竞争是「变慢」——后者在生产远更常见。**症状**：CPU 不高但吞吐上不去；dump 里十几条线程 BLOCKED 在同一个锁地址上；`pidstat -w` 的 cs 异常升高（07 章 §7.6）。

**定位**：三连拍后统计 BLOCKED 目标：

```bash
# 统计所有 BLOCKED 线程正在等待的锁地址
grep -A1 'java.lang.Thread.State: BLOCKED' jstack-*.txt \
  | grep 'waiting to lock' | awk '{print $5}' | sort | uniq -c | sort -rn
# 再反查持有者：哪个线程 locked 了该地址
grep -B5 '<0x000000076ab62208>' jstack-*.txt | grep -E '^"|locked'
```

**常见热点根因与解法**（按优先级）：

| 根因 | 典型场景 | 解法 |
|------|---------|------|
| 锁内做慢操作（IO/RPC/大计算） | synchronized 块里调下游接口 | 缩小临界区：只保护共享变量读写，IO 移出锁外 |
| 单例全局锁 | 全局一个对象锁挡住所有请求 | 分段锁（ConcurrentHashMap 思路）/按 key 哈希多把锁 |
| 数据结构选型 | `Collections.synchronizedXxx` / Vector / Hashtable | 换 ConcurrentHashMap、CopyOnWriteArrayList |
| 读多写少还互斥 | 读写共用一把锁 | StampedLock / ReentrantReadWriteLock |
| 计数器也上锁 | `synchronized` 统计计数 | AtomicLong / LongAdder（高并发写首选） |

**原理补充**：为什么竞争会让 CPU 也异常——重量级 monitor 阻塞涉及线程挂起/唤醒（futex 陷入内核，推高 `sy` 与上下文切换），轻量级阶段自旋烧用户态 `us`。所以「锁问题」可能以 CPU 问题（us 或 sy 高，见 07 章）或 RT 问题（本章）两种面孔出现，jstack -l 一抓便知。

---

### 8.6 服务假死：进程活着但不干活

**定义**：端口在监听、健康检查可能还通（TCP 探活层面），但业务请求全部超时或无响应。**本质**：几乎所有工作线程被同一件事永久挂住。假死是最考验「读栈」功力的场景。

```mermaid
flowchart TD
    S["进程活着但全部超时"] --> A["jstack三连拍"]
    A --> B{"工作线程栈顶在哪"}
    B -->|"socketRead0 读下游"| C["下游挂起且无超时<br/>→加connect/socket超时+熔断"]
    B -->|"parking 连接池"| D["连接池耗尽/泄漏<br/>→maxActive+归还泄漏检测"]
    B -->|"wait() 条件永不满足"| E["生产消费失衡<br/>→队列满且无消费者"]
    B -->|"awaitTermination/join"| F["优雅停机卡住/子线程未结束"]
    B -->|"大量BLOCKED同一地址"| G["锁风暴→8.5节"]
    B -->|"栈正常却都不动"| H["安全点长时间停顿<br/>→-Xlog:safepoint(JDK9+)<br/>或JFR查看"]
    B -->|"jstack本身都hang"| I["VM级挂死:safepoint/swap颠簸<br/>→06/10章,kill -3对比"]
```

**高频案例模式**：

1. **无超时的 HTTP 客户端**：下游服务 hang 住，本服务连接池（如 200 个连接）被逐个借走挂在 `socketRead0` 上，几分钟内全军覆没——**所有外呼必须显式设 connectTimeout + socketTimeout**，这是生产铁律；
2. **连接池配置倒挂**：线程池 100 线程共享连接池 maxActive=10，高峰期 90 个线程 park 等连接。比例原则：连接池 ≈ 并发线程数的同量级或明确背压设计；
3. **连接泄漏**：借了不还（异常路径漏 finally close），慢慢耗干。开启泄漏检测（HikariCP `leakDetectionThreshold`、Druid `removeAbandoned`）+ 监控 active/idle 曲线；
4. **优雅停机卡死**：shutdown 后 awaitTermination 无限等非守护线程——给 awaitTermination 加时限，超时 shutdownNow；
5. **Class 初始化死锁**：静态初始化块互相引用形成类加载层面的死锁，jstack 显示两线程 BLOCKED 在 `<clinit>`（`class init` 状态标记）。少见但极隐蔽，解法同样是打破循环引用。

**止血通用套路**：摘流量 → 抓现场（黄金五分钟清单，00 章）→ 重启恢复。根治必须回到「为什么所有线程能被同时挂住」——答案几乎总是「缺超时或缺隔离」。

---

### 8.7 虚拟线程不在本章视野内（JDK 21+）

本章全部手段（jstack 三连拍、`Thread.print -l`、线程名统计）只覆盖**平台线程**。服务若已启用虚拟线程（JDK 21+），parked 的虚拟线程不在传统 dump 里：jstack 线程很少不代表没请求在跑，carrier 栈顶也不能当请求栈读。虚拟线程的现场抓取（`Thread.dump_to_file -format=json`）、pinning 与 carrier 饥饿、连接池配合，见 [14 章 · 虚拟线程排查](14-virtual-threads.md)；假死时双份抓现场（本章传统 dump + 14 章 JSON dump）再处置。

---

## 常见误区

| 误区 | 正确认知 |
|------|---------|
| RUNNABLE 就是在执行代码 | 等 IO/epoll 也标 RUNNABLE，看栈顶帧定性（07 章同源原则） |
| WAITING 就是闲着没事 | 业务线程 WAITING on condition 多半是「资源没等到」，正是事故本体 |
| 死锁只能靠人工肉眼找 | jstack 尾部自动检测 synchronized 与 ReentrantLock 互等环路 |
| 线程越多吞吐越高 | 超过核数×(1+等待比) 后上下文切换吃掉收益；IO 密集用异步化而不是堆线程 |
| CallerRunsPolicy 万金油 | Web 容器里等于让 Tomcat 线程亲自跑任务，会拖垮整个容器 |
| unable to create thread 加 Xmx | 方向反了：加大堆挤占 native 内存更易触发；应查线程来源与 -Xss/ulimit |
| 队列设得越大越保险 | 大队列只是延迟暴露故障，RT 先劣化、内存后爆炸；有界+合理拒绝才是正道 |
| jstack 抓一帧就能定案 | 三连拍看演化：一次是快照，三次是录像 |

---

## 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 大面积超时怎么用线程 dump 定位？** 三连拍 `jstack -l`+top+jstat，读死锁段、状态分布、worker 栈顶（§8.2、§8.6）。追问：jstack 检 monitor 与 ownable synchronizers 死锁，检不出活锁/饥饿/DB 行锁（看 `SHOW ENGINE INNODB STATUS`）。
- **Q2 线程池执行顺序、为何禁 Executors？** core→队列→max→拒绝；Executors 无界队列/无限线程两宗罪（§8.3）。追问 core=0：任务先入队、无 worker 则永不执行（无界/有界未满队列），SynchronousQueue 入队失败才扩容。
- **Q3 synchronized vs ReentrantLock、锁升级？** 默认 synchronized，需 tryLock/可中断/公平/多 Condition 才用 Lock；升级无锁→偏向→轻量→重量不可逆（§8.1）。追问偏向锁废弃：撤销需安全点、现代高并发收益为负，JEP 374 于 JDK 15 默认禁用。
- **Q4 饥饿 vs 死锁 vs 活锁？** 死锁互等停、活锁让步无进展、饥饿长期拿不到资源（§8.2、§8.3）。追问池内饥饿：父任务占满 worker 又向同池提交子任务等待，拆池或改组合式异步。
- **Q5 假死但无明显 BLOCKED？** 按栈顶分流：socketRead0 挂下游、连接池耗尽、wait 永不到来、安全点长停顿、swap 颠簸（§8.6）。追问安全点确认：`-Xlog:safepoint`/JFR Safepoint 事件，权威讲解见 05 §5.3。
- **Q6 生产级线程池设计？** 有界队列、拒绝策略按语义、命名工厂、埋点、配置热更（§8.3）。追问动态调整：setCore/MaximumPoolSize 即时生效，DynamicTp/Hippo4j 是其产品化。
- **Q7 单接口偶发 30 秒超时？** 长尾先疑独占资源：trace 分段、连接池监控、dump 看 park 对象、定时任务对齐（§8.6）。追问 acquire timeout：池小/慢 SQL/连接泄漏三因，扩池只是缓解，acquire timeout 改有限值快速失败。

---
## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 三连拍原则 | jstack 间隔 5s 连抓 3 次，看状态演化而非单帧 |
| 六种状态 | NEW/RUNNABLE/BLOCKED/WAITING/TIMED_WAITING/TERMINATED；RUNNABLE≠在跑，看栈顶 |
| 死锁四条件 | 互斥/持有等待/不可剥夺/循环等待；破坏其一即预防，常用全局锁排序 |
| jstack 检测能力 | 自动检出 monitor 与 ReentrantLock 互等；检不出活锁/饥饿/DB 死锁 |
| TPE 四步投递 | core→队列→max→拒绝策略；无界队列使后两步失效 |
| Executors 禁令 | Fixed 用无界队列、Cached 无限线程；手动 new + 有界 + 命名工厂 |
| 拒绝策略坑 | CallerRuns 让容器线程下场跑任务；Discard 静默丢；Abort 至少可见 |
| 线程暴涨 | 先 uniq -c 统计名字分布找源头；OOM native thread 别加 Xmx，查 -Xss/ulimit/pids cgroup |
| 锁竞争热点 | grep waiting to lock 统计目标地址；缩小临界区/分段锁/LongAdder |
| 假死本质 | 所有工作线程被同一事件挂住；socketRead0 无超时与连接池耗尽占大头 |
| 外呼铁律 | 所有远程调用显式 connect+read 超时；连接池配 leak detection |
| 安全点停顿 | 线程「看似正常」实则全体停在 safepoint；-Xlog:safepoint/JFR 确认 |


## 本章出处

- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- [JEP 374](https://openjdk.org/jeps/374)（偏向锁废弃）
- 阿里《Java 开发手册》线程池规约
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

---

# 09 · 类加载与元空间：从双亲委派到 ClassLoader 泄漏

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. 类生命周期五阶段：**加载→验证→准备→解析→初始化**。运行期类相关问题几乎都出在「加载」（找不到/冲突）和「初始化」（静态块抛异常）两步。
> 2. **双亲委派**是防混乱的层级过滤：子加载器先问父辈，父辈管不了才自己来。破坏它的合法场景只有三类：SPI（线程上下文加载器）、容器隔离（Tomcat）、热替换。
> 3. **Metaspace（JDK8+ 取代 PermGen，JEP 122）默认无上限**，但会被动态类生成悄悄吃光：Groovy 脚本、CGLIB 代理、失控反射是三大来源。
> 4. `ClassNotFoundException`=「压根没找到字节码」；`NoClassDefFoundError`=「编译时有、运行时没了」或「**初始化失败被缓存**」。后者最阴险：第一次抛 `ExceptionInInitializerError`，之后全部 NCDFE。
> 5. 类加载器泄漏的本质：**Class 对象被其加载器钉住，加载器又被某个全局引用钉住**——一个没关的线程、一条缓存、一个 JDBC 驱动都能让整个 webapp 无法卸载。
> 6. 排查三板斧：`-Xlog:class+load`（谁加载了什么）、JDK 11+ `jcmd $PID VM.metaspace`+`VM.classloader_stats`（类与加载器统计；`GC.class_stats` 仅 JDK 8–13，14 弃用、15 移除，且默认请求 Full GC）、MAT「重复类 + ClassLoader 引用链」（泄漏实锤）。

---

### 9.1 背景原理：类加载体系

**三层加载器与委派模型**：

```mermaid
flowchart TD
    APP["Application ClassLoader<br/>classpath 应用类"] -->|"委托"| PLAT["Platform ClassLoader<br/>JDK9+ 扩展层(原Ext)"]
    PLAT -->|"委托"| BOOT["Bootstrap ClassLoader<br/>核心库 java.* C++实现"]
    BOOT -->|"自己能加载"| R1["返回核心类"]
    BOOT -->|"加载不了"| P1["回退给 Platform"]
    P1 -->|"能加载"| R2["返回扩展类"]
    P1 -->|"也加载不了"| A1["回退给 Application<br/>自己加载"]
```

**为什么要双亲委派**：①安全——用户自定义 `java.lang.String` 永远轮不到自己加载，防止核心 API 被篡改；②唯一性——同一个类只被加载一次，全 JVM 共享一份 `Class` 对象。「相同类」的判定是 **加载器实例 + 全限定名** 二元组：同一个类被两个加载器各加载一次，互不兼容，赋值直接 `ClassCastException`。

**打破委派的三个合法理由**：

| 场景 | 打破方式 | 代表 |
|------|---------|------|
| SPI 服务发现 | 核心库反过来用 `Thread.currentThread().getContextClassLoader()` 加载实现类 | JDBC DriverManager 加载 mysql-connector |
| 容器应用隔离 | 子加载器先自己加载（child-first），每个 webapp 一个独立加载器 | Tomcat WebappClassLoader |
| 热替换 | 新建加载器重新加载同名类，旧的丢弃 | JRebel、脚本引擎 |

Tomcat 的 WebappClassLoader 是「混合模式」：JRE 核心类走委派（先父后己），webapp 自己的类 child-first 先自己找——既隔离了不同应用的同名依赖版本，又保证核心库唯一。

**类的卸载条件**（三者同时满足）：该类所有实例已回收；加载它的 ClassLoader 已回收；对应 Class 对象没有被引用。这就是为什么**类加载器泄漏必然伴随元空间上涨**——加载器活着，它加载的上万个 Class 全都活着。

---

### 9.2 Metaspace：从 PermGen 到元空间

JDK 8 移除永久代（JEP 122），类元数据移入 native 内存。关键差异与水位认知：

| 维度 | PermGen（≤JDK7） | Metaspace（≥JDK8） |
|------|------------------|--------------------|
| 位置 | 堆内连续区域 | native 内存（堆外） |
| 上限 | `-XX:MaxPermSize` 默认很小易炸 | 默认**无上限**（仅受进程内存约束） |
| 回收时机 | Full GC 时 | Full GC / 达到 `MetaspaceSize` 阈值触发回收 |
| 字符串常量池 | 在 PermGen 里 | 已在 JDK7 移入堆（别再用旧结论答题） |
| 相关参数 | PermSize/MaxPermSize（已废弃） | `MetaspaceSize`（首次触发阈值）、`MaxMetaspaceSize`、`CompressedClassSpaceSize` |

**两个容易误解的点**：

1. `MetaspaceSize` 不是初始大小，而是**首次触发元空间回收的水位线**（类似 GC 触发阈值）；默认约 20.8M 就开始回收，频繁触发会拖慢启动；
2. 使用压缩指针时类元数据放在 Compressed Class Space（默认上限 1GB），`java.lang.OutOfMemoryError: Compressed class space` 是独立于 Metaspace OOM 的另一种死法——大量类时两个都要盯。

监控命令：

```bash
jstat -gcmetacapacity $PID          # 列为 MCMN/MCMX/MC/CCSMN/CCSMX/CCSC(无 MU 列,MU 在 -gc/-gcutil)
jcmd $PID VM.metaspace              # JDK11+:committed/used 绝对值(水位判据看这个;JDK8 回退 jstat -gc 看 MC/MU)
jcmd $PID GC.heap_info              # 输出含 metaspace 与 class space 两行
# GC.class_stats 仅 JDK 8-13(14 弃用、15 移除,JDK-8235334/8232759;⚠️ 默认 FGC 慎用,
# JDK8 需 -XX:+UnlockDiagnosticVMOptions);11+ 用 VM.metaspace+VM.classloader_stats
jcmd $PID VM.class_hierarchy        # 类继承树+每类加载器
jcmd $PID VM.classloader_stats      # 各加载器:已加载类数/元空间占用(最直观;不存在 GC.class_loader_stats 这个命令)
```

---

### 9.3 类加载器泄漏与元空间膨胀

**典型症状**：热部署/长驻进程元空间缓慢上涨，FGC 后不回落；最终 `Metaspace` 或 `Compressed class space` OOM。普通应用不热部署也可能中招——只要运行期动态生成类。

**三大类生成来源**：

| 来源 | 机制 | 防控 |
|------|------|------|
| Groovy/Jython/JS 脚本引擎 | 每次编译脚本都生成新 Class + 新加载器 | 脚本缓存编译结果；限制执行次数；定期重建引擎实例 |
| CGLIB/ByteBuddy 动态代理 | 每个代理类都是真 Class；key 含 ClassLoader 组合 | 复用 Enhancer 配置；注意以业务对象为 key 的缓存别把代理类越积越多 |
| 反射膨胀 | 同一方法反射调用超阈值（默认 15 次）后 JDK 生成 BytecodeAccessor | 正常行为；失控场景是海量不同 Method 各自膨胀，用 MethodHandle 替代 |

**MAT 定位泄漏四步**：

1. dump 后打开 Histogram 按 `java.lang.Class` 聚合，或直接用 **Duplicate Classes** 查询——同一个类出现几百次=被反复加载；
2. 打开 **Class Loader Explorer**：按加载器分组看各类加载了几个类、占多少元空间；
3. 对可疑 ClassLoader 做 **Path to GC Roots**（exclude weak/soft references）：找到钉住它的那个强引用——常见是未停止的线程（ThreadLocal）、静态 Map 缓存、JDBC DriverManager 注册表；
4. 修复后验证：观察元空间 committed/used 是否回落（JDK 11+ `jcmd $PID VM.metaspace`，JDK8 看 `jstat -gc` 的 MC/MU），否则还有别的引用链。⚠️ 不要靠手动 `jcmd $PID GC.run`/System.gc() 强制 FGC 验证——那会造成停顿毛刺，且 `-XX:+DisableExplicitGC` 时无效；等自然 GC 周期或在灰度实例验证。取 dump 同样适用 04 章警告（默认 FGC/磁盘/敏感数据）。

**经典泄漏源清单**：

- 线程池没 shutdown：线程活着→ThreadLocal/上下文类加载器活着→webapp 加载器卸不掉；
- JDBC 驱动注册：`DriverManager` 是 Bootstrap 加载的，驱动对象反向引用 webapp 加载器（容器环境需 deregister 或依赖容器清理）；
- `shutDownHook`/`ThreadLocal.set` 未 remove；
- LogFactory / SPI 缓存持有旧加载器实例；
- 缓存 key 用了带 ClassLoader 的对象（如代理类本身）。

---

### 9.4 CNFE 与 NCDFE：一对最易混淆的异常

| 异常 | 全名 | 触发方式 | 典型根因 |
|------|------|---------|---------|
| ClassNotFoundException | 受检异常 | `Class.forName`/`ClassLoader.loadClass` 显式找不到字节码 | 依赖缺失/classpath 不对/加载器隔离（如 SPI 在错误的加载器里找实现） |
| NoClassDefFoundError | Error | JVM 隐式解析时（new/访问静态成员）找不到**已编译进代码**的类 | 运行时缺 jar、版本冲突被裁剪；或下述「初始化失败缓存」 |
| ExceptionInInitializerError | Error | 静态初始化块/静态字段抛异常 | NCDFE 的前奏：第一次失败后该类被标记为失败状态 |

**「第二次全变 NoClassDefFoundError」机制**（高频考点）：JVM 保证每个类只初始化一次，**失败的初始化也会被记住**。第一次访问抛 `ExceptionInInitializerError`（含原始堆栈），之后所有访问直接抛 `NCDFE`（往往只有一行，无根因信息）。所以看到成片 NCDFE 时必须翻最早的日志找 EIIE——`Caused by` 才是真相。

```mermaid
flowchart TD
    S["报错NoClassDefFoundError"] --> Q1{"最早日志里有<br/>ExceptionInInitializerError?"}
    Q1 -->|"有"| A["读EIIE的Caused by<br/>=静态块真实异常,修它"]
    Q1 -->|"没有"| Q2{"本地能跑,线上不行?"}
    Q2 -->|"是"| B["依赖范围/打包插件裁剪<br/>mvn dependency:tree 对比"]
    Q2 -->|"否"| C{"同名类多版本?"}
    C -->|"是"| D["jar冲突:mvn dependency:tree -Dverbose<br/>enforcer 插件锁版本"]
    C -->|"否"| E["加载器隔离:打印加载器身份<br/>getClass().getClassLoader()"]
```

排查工具：

```bash
# 谁在什么时候从哪里加载了某个类(启动参数加;⚠️ 只能启动时开启,运行中补不了;
#    落盘须配轮转,否则长时间写爆磁盘)
-Xlog:class+load=info            # JDK9+; JDK8 用 -verbose:class
-Xlog:class+load=info:file=/tmp/cl.log:filecount=5,filesize=50m   # 落盘分析(带轮转)

# 确认线上到底有没有这个类:11+ 用 VM.classloader_stats/MAT;GC.class_stats 仅 JDK 8-13
# (14 弃用、15 移除;⚠️ 默认 FGC,JDK8 需 -XX:+UnlockDiagnosticVMOptions)
jcmd $PID GC.class_stats | grep com.foo.Bar   # 仅 JDK 8-13
# 按加载器看类数/元空间占用(不受诊断开关限制)
jcmd $PID VM.classloader_stats | grep com.foo
```

> 实战提示：`ClassCastException: A cannot be cast to A` 这种「自己转自己失败」就是双加载器的铁证——两个 A 的定义相同但来自不同加载器。打印两侧 `getClassLoader()` 立刻水落石出。

---

### 9.5 常见误区

| 误区 | 正确认知 |
|------|---------|
| Metaspace 无上限就不用管 | 只是默认不限；吃的是进程 native 内存，会挤压堆外空间并触发系统 OOM Killer |
| NCDFE 就是缺 jar | 初始化失败被缓存同样表现为 NCDFE，先查最早的 EIIE |
| 字符串常量池在永久代/元空间 | JDK7 起已移入堆； PermGen 相关旧结论全部过时 |
| 双亲委派绝对不可破坏 | SPI/容器隔离/热替换是标准打破场景，关键是知道谁在什么层打破 |
| 类加载慢无所谓 | 大量 JAR 扫描(SPI/注解扫描)拖慢启动；启动期可用 `-Xlog:class+load` 分析耗时热点 |
| 重复类无害 | 同名类多版本=行为取决于加载顺序的「薛定谔依赖」，是线上偶现 bug 之源 |

---

### 9.6 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 双亲委派为何需要、哪些场景破坏？** 核心类唯一且防替换（§9.1）；破坏点 SPI 上下文加载器、Tomcat child-first、热替换新加载器——委派只是默认策略，JVM 只校验命名空间。
- **Q2 Metaspace vs PermGen、会溢出吗？** JDK8 元数据入 native、上限默认无界（§9.2）；会溢出，设 MaxMetaspaceSize 提前暴露、监控 MC/MU 斜率、MAT 查重复类。
- **Q3 CNFE vs NCDFE？** 显式加载找不到的受检异常 vs 隐式解析缺类的 Error（§9.4）。追问：初始化失败被缓存，后续直接 NCDFE 不带原因，静态初始化须幂等且不依赖不稳定外部状态。
- **Q4 类被哪个 ClassLoader 加载？** `getClassLoader()` 或 `-Xlog:class+load`（§9.1）。追问不停机：Arthas `sc -d`/`classloader`/`jad` 组合零成本确认。
- **Q5 老系统元空间涨满频繁 FGC？** 确认曲线不回落→Class Loader Explorer 找暴涨加载器→GC Roots 找钉住者（§9.3）。追问几千重复类：锁定脚本引擎/动态代理批量生成，治源头勿盲目调大上限。

---
### 9.7 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 类生命周期 | 加载→验证→准备→解析→初始化；问题集中在加载与初始化两步 |
| 双亲委派 | 子问父父不知再自载；安全+唯一；SPI/容器/热替换三类合法破坏 |
| 相同类判定 | ClassLoader 实例 + 全限定名；跨加载器赋值 CCE |
| Metaspace 要点 | JDK8 取代 PermGen(JEP122)；MetaspaceSize=回收水位非初始值；CompressedClassSpace 单独有上限 |
| NCDFE 双面性 | 缺 jar 或初始化失败缓存；先翻最早日志找 EIIE 的 Caused by |
| 泄漏本质 | Class 钉住 Loader，Loader 被线程/缓存/SPI 钉住；MAT 引用链定位 |
| 动态类三源 | Groovy 脚本、CGLIB 代理、反射 accessor 膨胀 |
| 排查三板斧 | -Xlog:class+load(启动时开+轮转) / 11+ VM.metaspace+VM.classloader_stats（GC.class_stats 仅 8–13，14 弃用 15 移除、默认 FGC）/ MAT Duplicate Classes |


## 本章出处

- [JEP 122](https://openjdk.org/jeps/122)（Metaspace）
- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- Tomcat wiki《Memory Leaks - ClassLoader leaks》（cwiki.apache.org）
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

---

# 10 · 堆外内存与容器环境：DirectBuffer、Netty 与 K8s

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. 堆外问题三症状：**RSS 远大于 Xmx**、`Direct buffer memory` OOM、容器里被 OOMKilled(137)——共同点是「堆看着健康，进程却死了」。
> 2. 进程内存 = **堆 + 元空间 + 线程栈 + CodeCache + GC 开销 + DirectBuffer/Netty 堆外 + JNI**。设 `-Xmx=容器 limit` 必死，堆外全家桶没留位置。
> 3. 定位堆外泄漏的顺序：NMT 看大盘 → pmap 看地址空间 → NativeMemoryTracking detail 分账 → Netty 泄漏检测开关抓真凶。
> 4. 容器 CPU 问题先看 `cpu.stat` 的 `nr_throttled`——**throttling 造成 RT 毛刺是「应用没病但被限流」的头号假象**。
> 5. JDK ≥8u191 才完整感知 cgroup；容器内推荐 `-XX:MaxRAMPercentage` 而不是写死 `-Xmx`。

---

### 10.1 背景：Java 进程的内存全景

```mermaid
flowchart LR
    P["JVM进程总内存(RSS)"] --> HEAP["Java堆<br/>Xmx"]
    P --> META["元空间+压缩类空间<br/>MetaspaceSize系"]
    P --> THREAD["线程栈<br/>线程数×Xss"]
    P --> CODE["JIT代码缓存<br/>ReservedCodeCacheSize"]
    P --> GC["GC自身开销<br/>G1/ZGC记忆集等"]
    P --> DIRECT["直接内存<br/>MaxDirectMemorySize/Netty"]
    P --> JNI["JNI/native库<br/>压缩器/加密库等"]
```

**关键结论**：`-Xmx` 只管第一块。生产估算 RSS 上限时用经验公式：

```text
上限估算 ≈ Xmx + MaxMetaspaceSize(默认无界!) + 线程数×Xss
      + ReservedCodeCacheSize + DirectBuffer上限
      + Netty池化内存 + GC工作集 + 杂项
# ⚠️ 这是把 reserved/上限当 RSS 的上限估算:未触碰页不计 RSS,会系统性高估;
#    实测 RSS/working set 用 smaps_rollup(Pss)与 cgroup memory.current,不要拿上限和当实测
```

K8s memory limit 按压测实测的 working set 峰值留余量（如 ×1.25，经验值），并给无界项（元空间/直接内存）显式封顶；只按上限公式配 limit 会过度预留。

---

### 10.2 堆外泄漏定位四板斧

**第一步：确认是不是真的堆外问题**

```bash
# 对比:堆使用 vs 进程RSS
jcmd $PID GC.heap_info            # 堆水位正常甚至很低
ps -o rss= -p $PID                # RSS 却远大于 Xmx+合理杂项
# 持续观察增长斜率:每分钟采样一次,涨不停=泄漏,平稳=配置不足或一次性开销
while true; do ps -o rss=,etime= -p $PID; sleep 60; done | tee rss-growth.log
```

**第二步：NMT 大盘分账**（⚠️ 只能启动时开启 `-XX:NativeMemoryTracking=summary`，运行中补不了；开销为经验值约 5%~10% 量级、随分配强度变化，summary 档较低，需压测确认）

```bash
jcmd $PID VM.native_memory summary
# 关键看这几行与历史基线对比:
#   Other / Internal (Unsafe.allocateMemory: JDK11+ 记 Other,JDK8 记 Internal,JDK-8199752)
#   Class (元空间)
#   Thread (栈)
#   Code (JIT)
# diff 模式看增量:jcmd PID VM.native_memory baseline 后过段时间再 diff
```

> 注意：Netty 池化分配走 `Unsafe.allocateMemory`，**会被 NMT 记账**，但分类随版本变：**JDK8 记 Internal，JDK11+ 记 Other**（JDK-8199752）。判据是看 Other（11+）/Internal（8）是否随 RSS 同涨，并结合 NMT detail 栈里的 `Unsafe_AllocateMemory0`/`DirectByteBuffer` 与 usedDirectMemory 判读——只盯 Internal 在 11+ 会误排除 Netty。NMT 真正看不到的是 JNI 自行 malloc/mmap 的内存；NMT 干净而 RSS 涨 = 嫌疑转向 JNI/native 库。

**第三步：pmap 地址空间画像**

```bash
pmap -x $PID | sort -k3 -rn | head -20   # 按 RSS 排序找大块匿名内存
# 64MB 一档的大块 anon 是 glibc malloc arena 的典型特征
# 多线程程序 arena 数暴涨导致虚拟内存巨大:MALLOC_ARENA_MAX=2 或换 jemalloc
# ⚠️ MALLOC_ARENA_MAX/LD_PRELOAD 只能启动前设置(改部署配置并重启),运行中 export 无效
```

**第四步：按嫌疑对象收网**

| 嫌疑 | 特征 | 抓捕手段 |
|------|------|---------|
| DirectBuffer 泄漏 | NMT Other（JDK11+）/Internal（JDK8）增长，detail 栈见 `Unsafe_AllocateMemory0`/`DirectByteBuffer`；`Bits.reserveMemory` 相关栈 | MAT dump 查 `java.nio.DirectByteBuffer` 实例总量与保留对象 |
| Netty ByteBuf 泄漏 | Netty 应用；PooledByteBufAllocator | `-Dio.netty.leakDetection.level=paranoid`(全量追踪非采样,仅测试/灰度排障,⚠️ 需重启生效) 日志出现 LEAK 记录即实锤 |
| glibc arena 碎片 | pmap 大量 64MB 匿名块；线程多 | MALLOC_ARENA_MAX=2 或 LD_PRELOAD=jemalloc/tcmalloc |
| JNI 库泄漏 | NMT 不动但 RSS 涨 | pmap 对比 + `perf top -g` 看 native 分配热点 |

---

### 10.3 容器内存：OOMKilled 与感知参数

**退出码 137 的判读**：137 只说明死于 SIGKILL——OOMKilled、人工 kill -9、liveness 探针杀都会是 137，不要只凭退出码归因。cgroup 记账含 page cache，触发量是 charged/working set 而非纯 RSS。确认 OOMKilled 优先看 `kubectl describe pod`/events（Reason: OOMKilled）与 cgroup v2 `memory.events` 的 `oom_kill` 计数（容器内通常无 dmesg 权限）；`memory.peak` 可看历史峰值。确属 OOMKilled 时 JVM 收不到任何机会打日志——这是和 Java OOM 最本质的区别。

```mermaid
flowchart TD
    S["容器退出码137"] --> A["kubectl events + memory.events oom_kill<br/>先分 OOMKilled/人工kill/探针杀"]
    A --> B{"RSS为什么超limit"}
    B -->|"Xmx设太大,堆外没余量"| C["降Xmx或改MaxRAMPercentage<br/>limit≥全量公式×1.25"]
    B -->|"堆外泄漏持续增长"| D["转10.2节四板斧定位"]
    B -->|"高峰期瞬时超限"| E["加内存或限流保护<br/>监控working set告警"]
```

**容器感知演进**（版本事实，面试常考）：

| JDK 版本 | 感知能力 |
|---------|---------|
| ≤8u121 | 完全不感知 cgroup，按宿主机 CPU/内存自适配 → 经典事故源 |
| 8u131–8u190 | 仅「可选」内存感知且需手工开启：JDK-8170888 实验性 `UseCGroupMemoryLimitForHeap`（`-XX:+UnlockExperimentalVMOptions -XX:+UseCGroupMemoryLimitForHeap`）；CPU 仍按宿主机 |
| 8u191+ | 默认完整感知 cpu/memory limit：JDK-8146115 的 8u191 回移（JDK-8207352），`UseContainerSupport` 默认开启 |
| JDK 10+ | JDK-8146115 原生落地（Fix Version 10）；`Runtime.availableProcessors()` 返回 cgroup 配额 |

所以「容器里 JVM 把宿主机 128 核当自己的核数」只发生在老版本——GC 线程数、ForkJoinPool.commonPool 并行度全部按核数膨胀，小 limit 容器直接被拖死。升级到 8u191+ 是治本，`-XX:ActiveProcessorCount=n` 是应急手动指定。

**推荐参数基线**：

```bash
# ⚠️ 以下数值均为示例,必须按压测水位推导,任意封顶会人为制造 OOM;改后需重启生效
# 版本门槛:MaxRAMPercentage JDK10 引入、回移 8u191,更早版本写此参数启动失败
# 容器内不写死 Xmx,用百分比(默认25%太保守)
-XX:MaxRAMPercentage=75.0        # 堆上限占 limit 的 75%(示例)
# 注意 MinRAMPercentage 默认 50:小容器实际生效的可能是它,75% 可能不生效,须一并核对;
# InitialRAMPercentage 与 Max 同设 75 会把初始堆钉死 limit 的 75%、启动即大堆 commit 丧失弹性,不要无脑同设
-XX:MaxMetaspaceSize=256m        # 元空间封顶示例(按实测水位+余量定)
-XX:MaxDirectMemorySize=512m     # 直接内存封顶示例(同上)
-Xss512k                          # 高线程数服务降栈(示例)
# 验证(不要假设 JVM 是 PID 1;VM.flags 只打非默认子集,验堆大小用 GC.heap_info):
jcmd $PID GC.heap_info
```

> 为什么是 75% 不是 90%：剩余 25% 要容纳元空间 + 栈 + CodeCache + DirectBuffer + GC 开销。堆吃满 limit 的场景下，一次 Metaspace 扩容就足以触发 OOMKill。

---

### 10.4 容器 CPU：throttling 假象

**现象**：RT 毛刺、压测吞吐上不去，但应用日志干净、GC 正常、CPU 使用率看着还「不高」。**根因**：CFS 配额机制——limit=2 核时每 100ms 周期只允许消耗 200ms CPU 时间，多线程瞬间用光配额后**全体线程被冻结到下个周期**。

```bash
# 版本判断:test -f /sys/fs/cgroup/cgroup.controllers 存在即 v2;否则看 /proc/self/cgroup(0:: 开头的行=v2)
# cgroup v2(统一层级):/sys/fs/cgroup/cpu.stat          # 容器根常即自身 cgroup;子组为 /sys/fs/cgroup/<path>/cpu.stat
# cgroup v1(cpu 控制器):/sys/fs/cgroup/cpu/<path>/cpu.stat  # <path> 见 /proc/self/cgroup 中 cpu 行;cpu,cpuacct 合挂时目录为 cpu,cpuacct
# 先由 /proc/self/cgroup 解析本进程 cgroup 路径再读该目录 cpu.stat;
# 直接 cat /sys/fs/cgroup/cpu.stat 仅在 private cgroup namespace 时才是容器自身,
# host namespace 下读到的是根组聚合值
cat /sys/fs/cgroup/cpu.stat   # 路径按上行解析结果替换
# nr_periods   :总周期数
# nr_throttled :被限流的周期数  ←关键指标
# v2 字段 throttled_usec(微秒);v1 才是 throttled_time(纳秒),不要混用
```

**判读标准**：`nr_throttled/nr_periods > 10%` 且业务毛刺时间点吻合 = throttling 实锤。Prometheus 里对应 `container_cpu_cfs_throttled_periods_total` 指标，务必加告警。

**解决选项**（按代价排序）：

1. **调大 CPU limit** 或干脆去掉 limit 只留 request（BestEffort/Burstable 有争议但很多团队实践如此）；
2. **降低突发并行度**：减少容器内线程数（Tomcat maxThreads、池大小），让配额平滑消耗；
3. **CFS period 调优**：100ms 默认周期对低延迟服务太粗，缩短 period 可减小单次冻结时长（v1 文件是 `cpu.cfs_period_us`、不存在 `cpu.cfs_period`；v2 在 `cpu.max` 第二字段；需改节点配置，谨慎）；
4. **JDK 侧配合**：确保 ActiveProcessorCount 与实际配额一致，避免 JIT/GC 线程过多抢业务线程配额。（`-XX:+UseContainerCpuShares` 是旧版参数，未核对版本支持前不要写进启动参数，不支持的 JDK 会因未知 -XX 拒绝启动。）

---

### 10.5 Netty 堆外内存专项

**DisableExplicitGC 机理（本节为权威讲解，06/12 章指针指此）**：`DirectByteBuffer` 的 native 内存由 `Bits.reserveMemory` 记账申请，堆壳被 GC 后靠 Cleaner 释放；分配超限时 `Bits.reserveMemory` 会主动 `System.gc()` 兜底，催 GC 回收堆壳、触发 Cleaner 归还 native 内存再重试。`-XX:+DisableExplicitGC` 把这次兜底一并禁掉，超限直接抛 `Direct buffer memory` OOM——这就是它成为堆外 OOM 帮凶的机理。替代方案是 `-XX:+ExplicitGCInvokesConcurrent`（显式 GC 改并发回收、不做 Full GC 停顿），并审查无意义的业务 `System.gc()` 调用。

Netty 是堆外问题最大来源，单独展开。Netty 池化分配经 `Unsafe.allocateMemory` 进 NMT（JDK8 Internal / JDK11+ Other，见 §10.2），判读别只盯 Internal。**PooledByteBufAllocator** 默认开启，内存走 `PlatformDependent.usedDirectMemory()` 记账（受 `-Dio.netty.maxDirectMemory` 控制，0 表示跟随 JVM Bits 记账）。

**泄漏检测分级**：

```bash
-Dio.netty.leakDetection.level=simple    # 默认:采样约1%的Buf
-Dio.netty.leakDetection.level=advanced  # 采样+访问点堆栈
-Dio.netty.leakDetection.level=paranoid  # 全量检测,仅排障期用,性能损耗大
```

日志出现 `LEAK: ByteBuf.release() was not called before it's garbage-collected` 即有 Buf 忘了 release。**常见泄漏姿势**：①自定义 Handler 异常路径没在 finally 里 release；②`ctx.writeAndFlush(retainedDuplicate())` 后误以为自动释放；③把 Buf 存进集合/异步回调后无人负责释放；④pipeline 断链导致 TailContext 兜底逻辑没走到。

**无 dump 定位法**（线上首选）：

```bash
# Netty 自带指标:Arthas ognl 主动取值(watch 是拦截调用观测,无业务调用永无输出)
ognl '@io.netty.util.internal.PlatformDependent@usedDirectMemory()'
# 观察增长斜率;配合 leakDetection=paranoid 跑一段时间,LEAK 日志会给出
# 最近一次访问的堆栈(RECENT 记录),直接指向忘 release 的业务代码行
```

**堆外 vs 堆内 Buf 选择**：堆外省一次 socket 写出前的拷贝，但生命周期管理更危险。原则：**谁分配谁负责释放，跨线程传递用 `retain()/release()` 配对或 touch() 标记**；不确定时用 `ReferenceCountUtil.releaseLater()` 兜底（仅测试期）。

---

### 10.6 常见误区

| 误区 | 正确认知 |
|------|---------|
| Xmx 设为容器 limit 的 100% | 堆外全家桶没空间，必 OOMKill；堆 ≤limit 的 75% |
| NMT 能看到所有 native 内存 | JNI 自行 malloc/mmap 绕过记账；但 Netty Unsafe.allocateMemory 会进 NMT（JDK8 Internal / JDK11+ Other），11+ 只盯 Internal 不动不能排除 Netty |
| RSS 大就是泄漏 | glibc arena/一次性映射也撑大 RSS；先看斜率再定性 |
| 老 JDK 在容器里没问题 | ≤8u121 完全不感知 cgroup、GC 线程按宿主机核数膨胀；8u131–8u190 还要手工开实验性内存感知；至少升 8u191+ |
| CPU 用率不高就没瓶颈 | CFS quota 下 throttling 时使用率反而不饱和；看 nr_throttled |
| Netty LEAK 日志可以忽略 | 每条都是真实的释放遗漏；量大后直接演化为 DirectMemory OOM |

---

### 10.7 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 容器频繁被杀（137）排查？** 先 events+`memory.events` oom_kill 确认 OOMKilled，再按 limit 对 RSS 构成算账（§10.3）。追问预防：Meta/Direct 封顶、working set 告警设 limit 80%、压测验证 RSS 平台期。
- **Q2 MaxDirectMemorySize 限制什么？** 只限 java.nio Bits 记账通道，Netty/JNI 不在此列（§10.2）。追问与 System.gc() 关系及 DisableExplicitGC 事故机理见 §10.5，替代 `-XX:+ExplicitGCInvokesConcurrent`。
- **Q3 CPU throttling、利用率 60% 为何还卡？** quota 在 period 内被突发耗尽后整组冻结，RT 毛刺而均值不高，看 cpu.stat throttled 比例对齐（§10.4）。追问无银弹：调大/去 limit 与控制容器内并行度二选一权衡。
- **Q4 ByteBuf 为何引用计数？** GC 只管对象壳，引用计数让 native 释放确定性归还池（§10.5）。追问 leak detection：弱引用+ReferenceQueue，回收后查 refCnt 未归零即报，paranoid 全量追踪仅排障开。
- **Q5 容器内存规格怎么估？** 堆按 MaxRAMPercentage、累加 Meta/CodeCache/栈/Direct 固定项、预留约 15%、压测 RSS ≤ limit×85%（§10.1、§10.3）；模板数值须按压测水位推导，见 12 §12.3。

---
### 10.8 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 进程内存构成 | 堆+元空间+栈+CodeCache+GC开销+DirectBuffer+JNI；Xmx 只管第一项 |
| RSS 公式 | 上限估算≈Xmx+Meta上限+线程数×Xss+CodeCache+Direct上限（reserved 当 RSS 会高估）；limit 按实测 working set 峰值留余量 |
| 137 处理链 | events/memory.events 先分 OOMKilled/人工/探针 → 算账分摊 → 封顶无界项 → 泄漏另查 |
| 容器感知分界 | ≤8u121 不感知；8u131–8u190 仅实验性内存感知(需手工开)；8u191+(JDK-8146115 回移)/JDK10 起完整感知；ActiveProcessorCount 应急 |
| MaxRAMPercentage | 容器首选而非写死 Xmx；75% 给堆外留活路 |
| NMT 边界 | summary/detail 分账，baseline/diff 看增量；Netty Unsafe 分配 JDK8 进 Internal、11+ 进 Other（看 detail 栈 Unsafe_AllocateMemory0），看不到 JNI 自行 malloc/mmap；只能启动时开启 |
| pmap 特征 | 64MB 匿名块=glibc arena；MALLOC_ARENA_MAX=2 或 jemalloc（均需启动前设置+重启） |
| throttling 判据 | nr_throttled/nr_periods>10% 且毛刺吻合；使用率不高也会卡 |
| Netty 泄漏检测 | simple 默认 1% 采样；paranoid 全量排障；LEAK 日志即实锤 |
| DisableExplicitGC 坑 | 禁了显式 GC 后 DirectBuffer 分配失败的 System.gc() 兜底失效 |


## 本章出处

- [Netty 官方文档](https://netty.io/)
- [Kubernetes 官方文档](https://kubernetes.io/) 资源管理与 OOMKilled 相关章节
- [Linux 内核 cgroup v2 文档](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

---

# 11 · 生产案例集：10 个典型故障场景

> 主讲版本：JDK 8/11/17/21/25（案例为典型场景综合，版本差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **本章定位**：前 10 章的方法论落到典型场景。每个案例按「症状→排查→根因→修复→复盘要点」组织。**来源口径**：仅案例 1 有具体文章出处，其余为公开社区案例的综合拼凑（各节「来源」行注明类型），并非逐篇可核验的单一出处；文中具体数字（如百分比、RT、对象量级）除案例 1 外均为**示意值**，不要当真实数据引用。读案例的目的是**建立「症状→第一反应」的条件反射**。

---

### 11.1 案例索引

| # | 案例 | 类别 | 对应章节 |
|---|------|------|---------|
| 1 | 正则回溯打满 CPU | CPU | 07 §7.3 |
| 2 | 大量线程 BLOCKED，日志框架锁风暴 | 锁竞争 | 08 §8.5 |
| 3 | 无界队列 OOM：FixedThreadPool 堆积 | 线程池 | 08 §8.3 |
| 4 | 元空间持续上涨（Groovy 脚本引擎） | 类加载/元空间 | 09 §9.3 |
| 5 | 容器反复 OOMKilled 137 | 容器内存 | 10 §10.3 |
| 6 | Netty ByteBuf 泄漏导致 Direct OOM | 堆外 | 10 §10.5 |
| 7 | G1 Humongous 引发周期性长停顿 | GC | 06 §6.4 |
| 8 | 缓存无界膨胀致堆 OOM | 内存泄漏 | 04 |
| 9 | 下游 hang 死拖垮连接池（假死） | 线程假死 | 08 §8.6 |
| 10 | ThreadLocal 泄漏 + 类加载器无法卸载 | 泄漏/类加载 | 09 §9.3 |

> 本章当前收录 **10 个典型场景**（索引见 11.1）；各节「来源」行标注来源类型，数字为示意（案例 1 除外）。

---

### 11.2 案例 1：一个正则表达式引发的血案

**来源**：陈树义《一个正则表达式引发的血案》（腾讯云社区/知乎专栏，zhuanlan.zhihu.com/p/38229530）

- **症状**：CPU 接近 100%，dump 里大量堆栈（示意量级）全部指向同一个 `validateUrl` 方法。
- **排查**：导出线程 dump 定位到 URL 校验正则 → 单测复现：用问题 URL 匹配 `^([hH][tT]{2}[pP]://...)([A-Za-z0-9-~]+.)+...+$`，进程 CPU 飙高（原文数据） → regex101 直接提示 catastrophic backtracking。
- **根因**：URL 含字符类未覆盖字符（`%5E` 的 `%` 等），嵌套贪婪组 `((...)+.)+` 回溯爆炸；每个请求卡死在校验上，线程堆积打满 CPU。
- **修复**：对出问题量词改用占有量词 `++` 阻止交还字符（注意占有量词可能改变匹配语义，改后须回归校验匹配结果）；上线前用 regex101 检测危险正则。
- **复盘要点**：补字符类只是打补丁——下次换个特殊字符还会复发。正则 DoS 要从模式本身消除，而不是修补输入。

---

### 11.3 案例 2：日志框架引发的锁风暴（BLOCKED 集群）

**来源**：HeapDump 社区与美团技术团队多起同类复盘综合

- **症状**：接口 RT 大幅劣化（示意：20ms→2s+），CPU 不高；jstack 三连拍显示几十个业务线程全部 `BLOCKED (on object monitor)`，等待目标高度集中在同一个锁地址，持有者栈顶落在日志 Appender 的同步写盘方法里。
- **排查**：统计 `waiting to lock <0x…>` 目标分布（08 章 §8.5 脚本）→ 反查持锁线程：正在写一条超大报文日志到慢速磁盘（IO await 高）→ 所有经过该 logger 的请求排队。
- **根因**：同步 Appender 全局锁 × 慢磁盘 IO = 串行化所有业务线程。「锁内做 IO」是锁风暴的头号配方。
- **修复**：换异步日志——注意区分：Log4j2 的 AsyncLogger（Disruptor 无锁队列）与 Logback 的 AsyncAppender（有界队列+丢弃策略）机制与参数完全不同，按所用框架配置；大报文截断脱敏后再记；磁盘问题单独治理。
- **复盘要点**：看到大面积 BLOCKED 先问三件事——谁持有？持有多久？为什么这么久？答案通常指向「临界区里混进了 IO」。

---

### 11.4 案例 3：FixedThreadPool 无界队列堆积 OOM

**来源**：阿里《Java 开发手册》强制规约的典型事故原型 + HeapDump 社区复盘

- **症状**：批量处理服务运行数小时后 `OutOfMemoryError: Java heap space`；dump 直方图显示海量（示意量级） `LinkedBlockingQueue$Node` 与待处理任务对象。
- **排查**：dump 支配树显示队列对象支配了绝大部分堆（示意） → 队列 size 数百万 → 线程池是 `Executors.newFixedThreadPool(8)`（无界队列）→ 追查任务耗时：上游依赖接口从 50ms 劣化到 5s，生产速率远超消费。
- **根因**：无界队列让「背压」彻底失效——下游一慢，内存变成蓄水池，max/拒绝策略形同虚设。OOM 只是最终表现，真凶是下游劣化无人知晓。
- **修复**：手动 new ThreadPoolExecutor + 有界队列（容量=可接受延迟×吞吐）+ AbortPolicy 快速失败 + 队列深度监控告警；下游加超时熔断。
- **复盘要点**：队列不是越大越好——**有界队列是系统的神经末梢**，满了会喊疼（拒绝/告警），无界队列只会闷声膨胀到死。

---

### 11.5 案例 4：Groovy 脚本引擎吃光元空间

**来源**：HeapDump 社区《Metaspace 内存泄漏》系列案例综合

- **症状**：规则引擎服务每两周左右 Metaspace OOM；FGC 后元空间只降一点点继续涨。
- **排查**：`jcmd $PID VM.classloader_stats` 发现数千个 GroovyClassLoader 实例、每个加载了几十个脚本类 → MAT Duplicate Classes 显示同名规则类重复上百次 → 对某个 GroovyClassLoader 做 Path to GC Roots：被业务静态 Map 缓存钉住（缓存 key 是规则 ID，value 连着旧加载器编译产物）。
- **根因**：每次规则热更新都新建加载器重新编译脚本，但旧版本被缓存引用无法回收——Class 钉住 Loader，Loader 钉住整套元数据。
- **修复**：规则更新时显式移除旧缓存项并释放旧加载器；Groovy 引擎设置脚本编译结果复用；MaxMetaspaceSize 封顶提前暴露问题。
- **复盘要点**：「动态生成类」的服务必须回答一个问题——**旧类和旧加载器由谁在什么时候释放？** 答不出来就是定时炸弹。

---

### 11.6 案例 5：容器反复 OOMKilled 137

**来源**：Kubernetes 社区与各大厂容器化迁移复盘综合

- **症状**：JVM 从物理机迁入 K8s 后每天被杀数次；应用日志干净没有任何 OOM 记录；`kubectl describe pod` 显示 `Last State: OOMKilled, Exit Code: 137`。
- **排查**：先查 `kubectl describe pod`/events（Reason: OOMKilled）与 cgroup v2 `memory.events` 的 `oom_kill` 计数确认是 OOMKilled 而非人工 kill/探针杀（`dmesg` 仅宿主机辅助，容器内通常无权限）→ RSS 峰值 ≈ limit；账本核算：Xmx=limit×90%（照搬物理机习惯），加上元空间 200M + 栈 300M + CodeCache 240M + DirectBuffer，堆外直接溢出 → 且基础镜像是 JDK 8u111（≤8u121 完全不感知 cgroup，GC 线程按宿主机核数开满，堆外又没封顶，两项叠加）。
- **根因**：双重问题——Xmx 占比过大挤掉堆外 + 老 JDK 感知错误核数导致线程/GC 过度配置。
- **修复**：升级 8u191+；`-XX:MaxRAMPercentage=75 -XX:MaxMetaspaceSize=256m -XX:MaxDirectMemorySize=512m`；limit 调整为峰值 RSS×1.25；working set 80% 告警。
- **复盘要点**：容器化不是「打包成镜像」就完了——**内存预算表必须重做，JDK 版本是第一检查项**。

---

### 11.7 案例 6：Netty ByteBuf 泄漏拖垮网关

**来源**：Netty 官方 leak detection 文档场景 + HeapDump 社区网关案例综合

- **症状**：API 网关运行 3~5 天后突发 `OutOfMemoryError: Direct buffer memory`；重启恢复，周期复发；RSS 缓慢爬升。
- **排查**：NMT Other（JDK11+；JDK8 为 Internal）持续上涨（Netty 池化分配走 Unsafe.allocateMemory、会被 NMT 记账，分类版本差见 10 §10.2）→ Arthas `ognl '@io.netty.util.internal.PlatformDependent@usedDirectMemory()'` 主动取值确认水位斜率 → 在灰度实例开 `-Dio.netty.leakDetection.level=paranoid`（全量追踪、需重启）后日志出现 LEAK 记录，RECENT 堆栈指向自定义 Handler：解析失败分支 return 时没有 release。
- **根因**：异常路径漏释放。正常请求都走 TailContext 自动释放，只有特定畸形报文触发 early-return 分支——低频路径的泄漏最难在测试期暴露。
- **修复**：该分支 finally 里 ReferenceCountUtil.release(msg)；CI 增加 Netty 泄漏检测回归用例（paranoid 模式跑压测）。
- **复盘要点**：引用计数的铁律是**所有路径都要 release，包括异常路径**。leak detection 平时就开 simple 档，别等出事才想起来。

---

### 11.8 案例 7：G1 Humongous 周期性长停顿

**来源**：美团技术团队《Java 中 9 个常见的 G1 问题》与社区 G1 调优复盘综合

- **症状**：每 30 分钟一次 RT 毛刺（200ms~1s）；GC 日志显示 Young GC 正常但偶发 `Pause Full (G1 Compaction Pause)`；humongous regions 分配频繁。
- **排查**：对齐毛刺时间点与定时任务执行时间吻合 → 该任务批量拉取大列表反序列化为超大对象数组 → 单对象 > Region 大小一半即 Humongous，直接进老年代并造成碎片 → 触发并发标记后紧跟 Full GC 压缩。
- **根因**：Humongous 对象绕过分代设计直达老年代，反复制造碎片。「大对象」不一定大——Region 4MB 时一个 2MB 数组就算。
- **修复**：任务分批处理把单对象降到 KB 级；`-XX:G1HeapRegionSize=16m` 应急调大；监控 humongous region 占比。
- **复盘要点**：G1 的性能问题先问三件事——**有没有大对象？Mixed 回收跟不跟得上？并发标记周期多密？** 周期性毛刺优先怀疑定时任务。

---

### 11.9 案例 8：本地缓存无界膨胀堆 OOM

**来源**：HeapDump 社区《MAT 分析堆溢出》典型案例

- **症状**：查询服务堆使用率缓慢上涨，FGC 能短暂回落但基线持续抬升，最终 heap space OOM。
- **排查**：两份 dump（间隔一天）MAT 直方图对比，某业务 DTO 对象数量翻倍增长 → 支配树指向静态 HashMap 缓存 → 代码审查确认缓存 key 含用户上下文参数，实际基数远超预期（原以为千级，实为百万级）且无淘汰策略。
- **根因**：「缓存」没有容量上限、没有过期、key 设计基数失控——本质是无界集合伪装成缓存。
- **修复**：换 Caffeine 设置 maximumSize + expireAfterWrite；监控缓存条数与命中率；容量评估写进设计文档。
- **复盘要点**：任何进程内缓存上线前必须回答三个数字——**最大多少条？每条多大？过期多久？** 答不出就不配上生产。

---

### 11.10 案例 9：下游 hang 死拖垮连接池（服务假死）

**来源**：美团技术团队超时治理文章 + 社区故障复盘综合

- **症状**：订单服务突然全量超时，进程存活、健康检查通过；jstack 三连拍显示全部工作线程 WAITING/RUNNABLE 卡在 HTTP client 的 socketRead0。
- **排查**：栈顶全部 socketRead0 且无 readTimeout 配置 → 下游依赖某外部接口因网络抖动 hang 住 → 本服务连接池 50 个连接被逐步借空 → 新请求全部阻塞在 acquire。
- **根因**：外呼无超时 × 连接池有限 = 故障传导链。下游 hang 住多久，本服务就死多久。
- **修复**：connectTimeout=1s / socketTimeout=3s 全量覆盖；连接池 maxWait 设上限；核心依赖加 Sentinel 熔断；超时预算层层递减（入口 10s→RPC 3s→DB 1s）。
- **复盘要点**：**超时是分布式系统的生命线**。没有显式超时的远程调用等于把线程生命周期交给最不可控的外部系统。

---

### 11.11 案例 10：ThreadLocal 泄漏导致 webapp 无法卸载

**来源**：Tomcat 官方 wiki《Memory Leaks - ClassLoader leaks》+ HeapDump 社区案例综合

- **症状**：热部署多次后元空间上涨不回落，最终 Metaspace OOM；每次 redeploy 都加重。
- **排查**：MAT Class Loader Explorer 显示多个旧 WebappClassLoader 未被回收 → Path to GC Roots：线程池里的常驻线程 ThreadLocalMap 持有旧加载器加载的对象 → 该线程是应用自建池，webapp 卸载时未 shutdown。
- **根因**：应用自建线程池未 shutdown，常驻线程的 ThreadLocalMap 与 contextClassLoader 强引用旧 WebappClassLoader 加载的对象/加载器本身 → 加载器卸载条件永远不满足。ThreadLocal 在线程池场景下 set 后不 remove 就是泄漏。
- **修复**：应用停止钩子里 shutdown 自建线程池；Filter/Interceptor finally 里 remove ThreadLocal；升级 Tomcat 利用其卸载期清理告警定位。
- **复盘要点**：类加载器泄漏的排查口诀——**找到没死的线程，顺着 ThreadLocal 找到不该活的引用**。

---

### 11.12 复盘方法论：从个案到体系

| 维度 | 提炼动作 |
|------|---------|
| 止血 | 每个案例记录「当时怎么快速恢复的」，沉淀成一键预案 |
| 监控补位 | 问「哪个指标能让我下次提前 30 分钟知道」——队列深度/throttling/RSS 斜率都是这样补上的 |
| 代码防线 | 把根因翻译成编码规约检查项（超时必填/缓存三数字/异常路径 release） |
| 演练验证 | 修复后主动注入同类故障（混沌工程）验证防线有效 |
| 归档 | 案例编号入库，新人培训教材 = 本章节 |

---

### 11.13 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 正则回溯案 | 嵌套量词+未覆盖字符=CPU 打满；独占模式根治 |
| 锁风暴案 | BLOCKED 集中同一地址→查持锁者栈顶；锁内禁 IO |
| 无界队列案 | FixedThreadPool+慢下游=慢性 OOM；有界队列是神经末梢 |
| 元空间泄漏案 | 动态类服务必答「旧 Loader 谁释放」；jcmd VM.classloader_stats 一眼定位 |
| 137 案 | Xmx≤75% limit+封顶无界项+JDK≥8u191 三件套 |
| Netty 泄漏案 | 异常路径漏 release 最隐蔽；paranoid 档抓现行 |
| Humongous 案 | 周期性毛刺先对齐定时任务；G1 先查大对象 |
| 缓存膨胀案 | 上线前必须答出容量/大小/TTL 三个数字 |
| 假死传导案 | 无超时外呼+连接池=故障传导链；超时预算层层递减 |
| ThreadLocal 案 | 线程池 set 不 remove 即泄漏；顺 ThreadLocal 找钉住 Loader 的线程 |


## 本章出处

- 来源口径见章首与 [13 章附录 §13.6](13-appendix-references.md#136-案例与资料来源索引)：仅案例 1 有具体文章出处，其余为公开社区案例综合，数字为示意值
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

---

# 12 · JVM 参数速查：常用参数、版本变化与危险黑名单

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. 生产参数原则：**少即是多**——JVM 默认值经过大规模验证，只调你理解且有数据支撑的参数；每个参数改动都要有前后对比。
> 2. 容器基线四件套：`MaxRAMPercentage=75` + `MaxMetaspaceSize` 封顶 + `MaxDirectMemorySize` 封顶 + JDK ≥8u191。
> 3. 高危黑名单：`DisableExplicitGC`（堆外 OOM 帮凶）、`-Xmn` 与 G1 混用、老版本 CMS/PermGen 参数在新 JDK 上直接拒绝启动。
> 4. 排障三开关要会背：GC 日志（`-Xlog:gc*`）、OOM 自动 dump（HeapDumpOnOutOfMemoryError）、NMT（NativeMemoryTracking）——**平时就该开着**，出事再开就晚了。

---

### 12.1 必会参数速查

| 参数 | 含义 | 默认值 | 备注 |
|------|------|--------|------|
| `-Xms` / `-Xmx` | 初始/最大堆 | 物理内存 1/64 / 1/4 | 生产两者设相等避免伸缩抖动 |
| `-Xss` | 线程栈大小 | 1M（64位 Linux） | 高线程数服务可降 512k |
| `-XX:MetaspaceSize` | 元空间回收触发水位 | ~20.8M | 不是初始大小！启动慢可适当调大 |
| `-XX:MaxMetaspaceSize` | 元空间上限 | 无限 | **生产必封顶**，防 native 被吃光 |
| `-XX:MaxDirectMemorySize` | 直接内存上限 | ≈Xmx | 显式设置，别让它默认跟随堆 |
| `-XX:ReservedCodeCacheSize` | JIT 代码缓存 | 240M~512M(按版本) | 大量动态类生成时注意关闭分层后耗尽 |
| `-XX:MaxGCPauseMillis` | G1 目标停顿 | 200ms | 别设 <50ms，G1 会压缩吞吐换停顿 |
| `-XX:G1HeapRegionSize` | G1 Region 大小 | 堆/2048 取幂 (1~32M) | Humongous 频繁时调大 |
| `-XX:+HeapDumpOnOutOfMemoryError` | OOM 自动 dump | 关 | **生产必开**+配 HeapDumpPath |
| `-XX:+PrintGCDateStamps` 系(JDK8) / `-Xlog:gc*`(9+) | GC 日志 | 关(JDK8)/简(9+) | **生产必开**，落盘保留 |

---

### 12.2 GC 日志参数的版本分界（高频坑）

```bash
# JDK 8 写法(PrintGCDateStamps 等已移除,11+ 混用直接启动失败;PrintGCDetails/-Xloggc 仅废弃+告警)
-XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:/var/log/gc.log
# JDK 9+ 统一写法(-Xlog 是统一日志框架)
-Xlog:gc*,safepoint:file=/var/log/gc.log:time,uptime,level,tags:filecount=5,filesize=50m
```

| 场景 | JDK8 | JDK9+ |
|------|------|-------|
| GC 详情 | PrintGCDetails | -Xlog:gc* |
| 时间戳 | PrintGCDateStamps | :time 标签 |
| 安全点 | PrintSafepointStatistics（JDK11 废弃、后续移除，照抄进新 JDK 启动参数可能起不来） | -Xlog:safepoint |
| 类加载 | -verbose:class | -Xlog:class+load |

> 面试常考：为什么老参数在 JDK11 报 `Unrecognized VM option`？JEP 158/JEP 271 重构了日志体系，但旧 Print* 开关要分三类看，不能一刀切：
>
> | 类别 | 例子 | JDK 11+ 表现 |
> |------|------|--------------|
> | **removed**（已移除） | `PrintGCDateStamps`、`PrintGCTimeStamps`、`UseGCLogFileRotation`、`NumberOfGCLogFiles`、`GCLogFileSize` | `Unrecognized VM option`，直接启动失败 |
> | **deprecated**（仍生效+告警） | `PrintGCDetails`、`-Xloggc` | 能启动，但打印 deprecated 警告并自动翻译为 `-Xlog`（11/17/21 均如此） |
> | **obsolete**（被忽略） | 部分历史开关 | 启动时打印 `Ignoring obsolete option` 后忽略 |
>
> 迁移时用 `jcmd PID VM.flags -all` 对照当前生效值；`jcmd PID help` 可列出该进程实际支持的全部诊断命令自查（jcmd 没有 `print_flags` 这个命令）。

---

### 12.3 容器环境推荐基线（示例模板，数值须按压测水位推导）

```bash
# ⚠️ 数值均为示例:任意封顶会人为制造 OOM,须按压测水位+余量推导;全部需重启生效
# 版本门槛:MaxRAMPercentage JDK10 引入/回移 8u191,更早写此参数启动失败
# ===== 内存 =====
-XX:MaxRAMPercentage=75.0
# MinRAMPercentage 默认 50:小容器实际生效的可能是它,须一并核对;
# InitialRAMPercentage 与 Max 同设 75 会把初始堆钉死 limit 的 75%、启动即大堆 commit,不要无脑同设
-XX:MaxMetaspaceSize=256m        # 示例值
-XX:MaxDirectMemorySize=512m     # 示例值
-Xss512k
# ===== GC(G1 默认即可满足大多数场景) =====
-XX:+UseG1GC
-XX:MaxGCPauseMillis=100            # 低延迟诉求再调,否则保持默认200
# ===== 排障(平时常开;NMT 开销为经验值约 5%~10% 量级、summary 档较低,需压测;NMT 只能启动时开启) =====
-Xlog:gc*:file=/var/log/gc-%t.log:time,uptime,tags:filecount=5,filesize=50m
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/data/dump/
-XX:NativeMemoryTracking=summary
# ===== OOM 后自动重启配合(K8s) =====
-XX:+ExitOnOutOfMemoryError          # OOM 即退出让编排系统重建(对 Java 层 OOME 是否触发须实测,见 03 章)
```

物理机大堆低延迟场景替换项：ZGC（JDK15+/推荐 17+）：`-XX:+UseZGC -XX:MaxRAMPercentage=75`；**JDK21 用分代须 `-XX:+UseZGC -XX:+ZGenerational`**（只写 UseZGC 在 21 上仍是非分代），JDK23 起分代默认、JDK24 移除非分代。Shenandoah 分代（JDK25 转正、默认仍单代）：`-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`。吞吐优先批处理：`-XX:+UseParallelGC`。

---

### 12.4 危险参数黑名单

| 参数 | 为什么危险 |
|------|-----------|
| `-XX:+DisableExplicitGC` | 让 DirectBuffer 分配失败的 System.gc() 兜底失效 → 堆外 OOM。用 `ExplicitGCInvokesConcurrent` 替代 |
| `-Xmn` / `-XX:NewRatio` 配 G1 | 显式新生代会禁用 G1 自适应暂停目标，等于自废武功 |
| `-XX:-UseCompressedOops`(64位) | 白白多耗内存；堆 >32G 时压缩指针自动失效、无需手动关 |
| PermGen/CMS 系参数在新 JDK | 分开看：MaxPermSize 在 JDK8 是 obsolete 警告忽略、后续多为忽略；真正拒绝启动的是 CMS 移除（JDK14，JEP 363）后的 `-XX:+UseConcMarkSweepGC` 等 CMS 参数 |
| `-XX:+AggressiveOpts` | JDK11 起废弃、后续 obsolete/移除，不要以为新 JDK 还能写；行为不可控 |
| 盲调 `-XX:MaxTenuringThreshold` | 对象晋升年龄机制复杂，乱调制造提前晋升或复制浪费 |
| `System.gc()` 调用点 | 不是参数但同罪：RMI/堆外分配外的显式调用应代码审查消灭 |

---

### 12.5 各 JDK 版本默认值关键变化（联网核实要点）

| 变化点 | 版本 | 说明 |
|--------|------|------|
| G1 成为默认 GC | JDK 9（JEP 248）→ JDK 27（JEP 523） | 8 及以前 server 默认 Parallel GC；9–26 默认 G1（受限环境仍会选 Serial）；**JDK 27 起所有环境默认 G1**（含原 Serial 场景，见 [13 章附录](13-appendix-references.md)） |
| CMS 废弃→移除 | JDK 9（JEP 291）→14（JEP 363） | UseConcMarkSweepGC 先警告后报错 |
| 偏向锁默认禁用→废弃 | JDK 15（JEP 374） | 「偏向锁提速」结论已过时 |
| ZGC 实验→正式 | JDK 11（JEP 333）→15（JEP 377） | 分代 ZGC 于 21 引入(JEP439)、23 成默认模式(JEP474)（见 [13 章附录](13-appendix-references.md)） |
| Shenandoah 分代转正 | JDK 25（JEP 521） | 25–27 默认仍单代；JEP 535（**28**）把默认改为分代，`satb` 模式被标记废弃并告警 |
| 容器感知 | 8u131 实验内存感知 → 8u191+/JDK 10 完整感知（JDK-8146115） | 老版本是容器事故之源；JEP 298 与容器无关（旧稿误引） |
| RMI 的分布式 GC 改动、字符串去重等微调 | 各版本不一 | 以 `jcmd PID VM.flags -all` 实测为准（`jcmd PID help` 列出可用命令） |

> 版本事实以 openjdk.org JEP 页面为准：初次核实 2026-08，JEP 298 归属、JEP 523/535、容器感知条目已于 2026-12-08 复核，详见 13-附录。

---

### 12.6 常见误区

| 误区 | 正确认知 |
|------|---------|
| 参数越多越专业 | 每个非默认参数都是长期负债；默认值优先 |
| MetaspaceSize 是元空间初始大小 | 它是首次回收触发的水位线 |
| DisableExplicitGC 无副作用 | DirectBuffer 兜底回收被废，堆外 OOM 风险陡增 |
| G1 一定要配 Xmn 调新生代 | 相反：显式新生代破坏 G1 自适应模型 |
| GC 日志开销大不能开 | 异步落盘开销 <1%；「出事才开」等于没有黑匣子 |
| 新参数老 JDK 通吃 | 日志/GC 参数跨版本差异大，升级前先跑 `jcmd PID VM.flags -all` 对比 |

---

### 12.7 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 生产配哪些 JVM 参数？** 内存/GC/排障三层，每参有监控依据（§12.1、§12.3）。追问只留三个：HeapDumpOnOutOfMemoryError、GC 日志、MaxMetaspaceSize 封顶——保命优先于提速。
- **Q2 DisableExplicitGC 惹什么祸？** 断 DirectByteBuffer 的 System.gc() 兜底致堆外 OOM，权威讲解见 10 §10.5；替代 ExplicitGCInvokesConcurrent 并审查无意义 System.gc()。
- **Q3 JDK9 后老 GC 日志参数为何启动失败？** removed 类（PrintGCDateStamps 等，JDK9/JEP 271）直接拒绝启动，deprecated 类（PrintGCDetails/-Xloggc）自动翻译仍能启动（§12.2）。追问迁移映射见 §12.2 表，测试环境比对后按版本分支切换。
- **Q4 GC 调参有效性怎么评估？** 指标先行、改前基线 ≥1 周、分位数对比、看副作用（指标口径见 06 §6.2/§6.7）。追问灰度：金丝雀→逐步放量→一键回滚；多数 GC 参数需重启，G1HeapRegionSize 非 manageable flag 改不了。
- **Q5 availableProcessors 与实际不符后果？** GC/JIT 线程数、commonPool 并行度全按宿主机核数配置，加剧 throttling（§12.3、10 §10.4）；Tomcat maxThreads 默认 200 与核数无关。追问修复：升级感知版本（8u191+/10+）、应急 ActiveProcessorCount、打印 availableProcessors() 验证。

---
### 12.8 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 参数哲学 | 少即是多；默认优先；每次改动带前后数据 |
| 容器四件套 | RAMPercentage75 + Meta 封顶 + Direct 封顶 + JDK≥8u191 |
| 排障三开关 | gc* 日志 / HeapDumpOnOOM / NMT——平时常开当黑匣子 |
| 日志版本分界 | JDK8 Print* vs 9+ -Xlog 统一框架；其中 PrintGCDateStamps/UseGCLogFileRotation 等 11+ 已移除（混用直接启动失败），PrintGCDetails/-Xloggc 仅废弃+告警 |
| 黑名单之首 | DisableExplicitGC 断堆外兜底；用 ExplicitGCInvokesConcurrent 替代 |
| G1 禁忌 | 别配 Xmn/NewRatio；别把 PauseMillis 压到 <50ms |
| MetaspaceSize 语义 | 回收触发水位线，不是初始容量 |
| 版本硬事实 | G1 默认=9；CMS 移除=14；偏向锁禁用=15；分代 ZGC 默认=23 |


## 本章出处

- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- [JEP 158](https://openjdk.org/jeps/158)、[JEP 248](https://openjdk.org/jeps/248)、[JEP 271](https://openjdk.org/jeps/271)、[JEP 291](https://openjdk.org/jeps/291)、[JEP 298](https://openjdk.org/jeps/298)、[JEP 333](https://openjdk.org/jeps/333)、[JEP 363](https://openjdk.org/jeps/363)、[JEP 374](https://openjdk.org/jeps/374)、[JEP 377](https://openjdk.org/jeps/377)、[JEP 439](https://openjdk.org/jeps/439)、[JEP 474](https://openjdk.org/jeps/474)、[JEP 521](https://openjdk.org/jeps/521)、[JEP 523](https://openjdk.org/jeps/523)、[JEP 535](https://openjdk.org/jeps/535)
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

---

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

---

# 15 · 磁盘 IO 与文件描述符：打满、泄漏与假死区分

> 主讲版本：JDK 8/11/17/21/25 通用（本章以 Linux 工具为主，JDK 版本差异处注明）；核实日期：2026-12-21
>
> 本章为 P3 追加章：编号接在附录 13 之后，但阅读顺序在附录之前（00–12 → 14 → 15 → 13 附录）。

> **📌 30 秒速览**
> 1. **load 高、CPU 不高**先想 IO 等待：Linux load 含 D 状态（不可中断睡眠，多为等磁盘）线程。`top` 看 `wa`（iowait）占比，`iostat -xz 1` 看设备 `await` 与 `%util` 定性（⚠️ 首行是自启动平均，丢弃）。
> 2. **磁盘打满**三步：`df -h` 定分区 → `du -xhd1` 逐层下钻 → 对不上时查 **deleted 但仍被进程打开的文件**（`lsof +L1`），这类空间 du 看不见、df 却实打实占着。
> 3. **`Too many open files`** 先数 fd：`ls /proc/$PID/fd | wc -l` 对照 `/proc/$PID/limits` 的 `Max open files`；再按类型/目标聚合，区分 socket 泄漏、文件未关、连接池无界。
> 4. Java 服务最常见的磁盘事故是**自己写满自己**：日志不轮转、GC 日志无轮转、heap dump 反复落盘。dump 与日志必须配轮转/上限/独立分区。
> 5. IO 假死与 CPU 假死判读相反：前者线程 D 状态、`wa` 高、栈顶在文件读写 native 帧；后者 `us` 高、栈顶在业务代码（07 章）。
> 6. 删文件不释放空间是经典坑：进程还开着 fd 时删日志只摘目录项，空间等进程关 fd/重启才回来——止血用截断（`: > file`）或重启进程，别只 `rm`。

---

### 15.1 背景原理：fd、页缓存与 D 状态

**文件描述符（fd）**是进程打开文件/socket/管道的句柄表索引。每个进程有软/硬上限（`RLIMIT_NOFILE`），超限时 `open/socket/accept` 失败并抛 `Too many open files`（Java 侧多为 `IOException`/`SocketException` 包装）。注意它与「线程数上限」「端口耗尽」是三件不同的事，报错原文先分清。

**页缓存**使「写成功」≠「落盘」：普通写先进页缓存，脏页由内核回写。磁盘慢时回写跟不上，写线程在 `write/fsync` 里被拖住；`fsync` 密集（如每条消息刷盘）把设备延迟直接暴露给业务线程。读侧同理：缓存未命中的随机读把线程挂进 D 状态等设备。

**D 状态（TASK_UNINTERRUPTIBLE）**：线程在内核里等 IO 完成，不可被信号打断（`kill -9` 也杀不掉，要等 IO 返回）。load average 统计 R+D 两类线程，所以**磁盘卡死时 load 冲高而 CPU 使用率很低**，这是与 CPU 假死最干净的区分信号。

```mermaid
flowchart TD
    S["load 高 / RT 塌陷"] --> Q1{"top 看 wa 与 us 谁高"}
    Q1 -->|"us 高"| H1["CPU 假死 → 07 章"]
    Q1 -->|"wa 高"| D1["iostat -xz 1 看 await/%util<br/>丢弃首行"]
    Q1 -->|"都不高"| H2["线程在等锁/连接池/下游<br/>→ 08 章 / 14 章"]
    D1 --> Q2{"df -h 满了吗"}
    Q2 -->|"满"| H3["§15.3 打满排查<br/>du 下钻 + deleted 文件"]
    Q2 -->|"不满但 await 高"| H4["设备慢/争抢:查同盘邻居<br/>fsync 密集/随机 IO 形态"]
```

---

### 15.2 定位手段（一）：iostat 判读

```bash
# ⚠️ 需 sysstat 包;首行是自启动以来平均值,丢弃看后续行(与 top/vmstat 同理)
iostat -xz 1 5        # -x 扩展统计 -z 跳过无活动设备,间隔 1s 采 5 次
vmstat 1 5            # 辅看:wa 列(iowait%)、bi/bo(块设备读写 KB/s),首行丢弃
top -b -d 1 -n 2      # 看第二帧:%Cpu 的 wa 占比;进程级看 D 状态线程数
ps -eLo pid,tid,stat,comm | awk '$3 ~ /^D/' | head   # 线程级:哪些线程卡在 D 状态(-L 按线程列)
```

关键列怎么读（`iostat -x` 设备行）：

| 列 | 含义 | 判读 |
|----|------|------|
| `r/s` `w/s` | 每秒读/写请求数 | 与业务量级对照，突增先查谁在刷盘 |
| `rkB/s` `wkB/s` | 每秒读/写 KB | 吞吐；小请求高 IOPS 与大请求高带宽是两种打法 |
| `r_await` `w_await` | 读/写平均等待（ms，含排队+服务） | 核心指标：与设备基线比，持续数倍于基线即设备在排队（经验量级，SSD/HDD/云盘基线差异大，不要套统一阈值） |
| `aqu-sz` | 平均队列长度 | 持续 >1 说明请求在排队等设备 |
| `%util` | 设备忙碌时间占比 | 接近 100% 只说明设备没闲过；多队列 SSD 在 100% 仍可扩吞吐，须与 await 联合判读，不能单看 util 定罪 |
| CPU 行 `%iowait` | CPU 空闲且有未完成 IO 的时间占比 | 高 iowait + 高 await = IO 瓶颈；只有 iowait 高而 await 正常，多为少量慢请求挂着，不必大动 |

Java 侧对齐：iostat 异常的时间段，对照 GC 日志（06 章）、应用日志量、dump 落盘记录——**先确认是不是自己在写**（日志洪水、dump、本地缓存刷盘），再怀疑设备与邻居。容器/云盘场景还要核对 IOPS/吞吐配额是否被打满（云厂商监控），本机 iostat 看不到配额天花板。

---

### 15.3 定位手段（二）：磁盘打满

```bash
df -h                 # 哪个分区满;注意容器 overlay 与挂载卷分别看
df -i                 # inode 是否耗尽(海量小文件时空间没满也会报 No space left)
# 逐层下钻找大户(⚠️ du 扫大目录有 IO 开销,生产低峰/限速; -x 不跨文件系统)
du -xhd1 /var/log 2>/dev/null | sort -h | tail
du -xhd1 /data/app 2>/dev/null | sort -h | tail
# df 与 du 对不上(差额大):查已删除但仍被打开的文件
lsof +L1 2>/dev/null | head -30    # NLINK=0 且 SIZE 很大的行就是元凶;⚠️ 需权限看全,容器内可能缺 lsof
ls -l /proc/$PID/fd 2>/dev/null | grep deleted   # 无 lsof 时按进程查
```

三类打满与处置：

1. **日志打满**：应用日志/GC 日志无轮转或轮转保留过多。止血截断当前文件（`: > app.log`，进程 fd 不变、空间立即释放；⚠️ 截断会丢日志证据，先确认已留样/已采集）；根治配轮转（大小+天数双上限）与日志级别治理。注意轮转方式：`copytruncate` 不需重启但有丢日志窗口；rename+通知进程重开（logback/log4j2 自带轮转属此类）无窗口但配置错时进程会继续写已改名文件。
2. **dump 打满**：`HeapDumpOnOutOfMemoryError` 反复触发、人工 dump 不清理。dump 目录与日志/数据**分分区**，配保留份数与过期清理；抓 dump 前先 `df -h`（00 章黄金五分钟已含此步）。
3. **deleted 文件占空间**：日志被外部脚本 `rm` 但进程 fd 未关，`df` 显示满、`du` 找不到。处置：让进程重开日志（重启/信号/框架 reload）或重启进程释放；预防：轮转交给日志框架或 logrotate 的 `copytruncate`/postrotate 通知，不要裸 `rm` 在写文件。

inode 耗尽单独记：`df -h` 有空间却报 `No space left on device`，查 `df -i`；常见于海量小文件缓存/会话文件，处置是清理+改存储形态（合并文件/换 KV 存储），加磁盘容量不解决 inode 上限（除非重建文件系统）。

---

### 15.4 定位手段（三）：Too many open files 与 fd 泄漏

```bash
# ① 当前用量 vs 上限
ls /proc/$PID/fd | wc -l
grep 'Max open files' /proc/$PID/limits    # 软/硬上限以进程实际值为准,不是当前 shell 的 ulimit
ulimit -n                                   # 仅当前 shell 参考;systemd 服务看 LimitNOFILE、容器看运行时配置
# ② 按目标聚合:泄漏的是哪类 fd
ls -l /proc/$PID/fd | awk '{print $NF}' | sed -E 's/\[[0-9]+\]/[]/' | sort | uniq -c | sort -rn | head  # socket:[12345] 归一化为 socket:[] 再聚合
# ③ 有 lsof 时看明细(⚠️ lsof 扫全进程可能慢,生产慎用全量;优先 -p 限定进程)
lsof -p $PID 2>/dev/null | awk '{print $5}' | sort | uniq -c | sort -rn   # TYPE 列:socket/REG/PIPE 等
# ④ 持续观察:泄漏是单调涨,正常波动会回落
while true; do echo "$(date +%T) $(ls /proc/$PID/fd | wc -l)"; sleep 60; done
```

判读分流：

| 聚合特征 | 高概率原因 | 处置 |
|----------|-----------|------|
| socket fd 单调涨 | 连接未关/连接池无界/下游半开连接堆积 | 查连接池配置与关闭路径；`ss -tanp` 看状态分布（CLOSE-WAIT 多 = 对端已关本地未关） |
| REG 文件 fd 涨 | 文件流未关（异常路径漏 close）、每请求打开不释放 | 代码审查 try-with-resources；临时调高上限只争取时间 |
| pipe/eventpoll 涨 | 框架/库资源未释放、Selector 未关 | 查 NIO/Netty 资源释放与版本已知问题 |
| 总量贴着软上限但不涨 | 上限本身太低（默认 1024 残留） | 按并发量级调 `LimitNOFILE`/容器 ulimit，并留余量；⚠️ 调上限需重启进程生效 |

socket 类再细看状态分布：

```bash
ss -tanp 2>/dev/null | awk 'NR>1 {print $1}' | sort | uniq -c | sort -rn  # 连接状态分布(需权限看进程列)
ss -tan state close-wait | wc -l    # CLOSE-WAIT 多=对端已关、本地未 close,典型连接泄漏签名
ss -tan state time-wait | wc -l     # TIME-WAIT 多且报 Cannot assign requested address 转 §15.8
```

原则：**调高上限是止血不是根治**。fd 单调涨就是泄漏，上限翻倍只是把事故推迟一倍时间；根治靠聚合特征定位未关闭路径。Java 侧可用 JFR/堆 dump 辅助找未关闭的流对象，但 fd 计数与聚合在 OS 层更快、更权威。

与虚拟线程的交叉（14 章）：虚拟线程让并发连接数可以远超平台线程时代，fd 上限与连接池大小成为先到的天花板；启用虚拟线程前先按目标并发核对 `Max open files` 与下游连接预算。

---

### 15.5 IO 等待与 CPU 假死区分

| 维度 | IO 假死（本章） | CPU 假死（07 章） |
|------|------------------|-------------------|
| top 分解 | `wa` 高、`us` 低 | `us` 高（或 GC 线程占满） |
| load vs CPU | load 高、CPU 使用率低（D 状态计入 load） | load 与 CPU 同高 |
| 线程状态 | 大量 D 状态；jstack 栈顶在文件读写 native 帧 | RUNNABLE 栈顶在业务/正则/序列化代码 |
| iostat | await/aqu-sz 持续高位 | 设备空闲 |
| 第一动作 | iostat+df 定性（§15.2、§15.3） | top -Hp → 十六进制 → jstack 对号 |

混合形态注意：磁盘慢会拖慢 GC 日志/日志落盘与 swap（若开启），表现为 GC 停顿与 IO 等待叠加；先治 IO 侧（打满/设备慢），再回 06 章看 GC 是否恢复正常，不要在 IO 事故中调 GC 参数。

---

### 15.6 iostat 样例判读与写形态问题

一份典型的 IO 瓶颈采样（数值示意，基线以自有设备为准）：

```text
Device            r/s     w/s    rkB/s    wkB/s   r_await w_await aqu-sz  %util
sda              12.0  4800.0    96.0  61440.0     2.10   48.60   12.4   99.8
```

读法：写请求 4800/s、写吞吐约 60MB/s 不算大，但 `w_await` 48.6ms、`aqu-sz` 12.4——请求在设备队列里排长队，写线程被拖住。此时查 Java 侧「谁在高频小写+刷盘」：日志同步落盘（logback/log4j2 同步 appender 每条 flush）、每消息 fsync 的本地队列、GC 日志与应用日志同盘争抢，都是常见形态。处置方向是**改写形态**（异步日志、批量刷盘、日志与数据分盘），而不是先换更大的盘。

反例形态：`%util` 100% 但 `await` 贴近基线、`aqu-sz` 低——多队列 SSD 正常满负荷，不要误报瓶颈。`r_await` 单独冲高而写正常，多为随机读打穿页缓存（本地缓存文件、冷数据扫描），先查读来源与缓存命中，再谈设备。

脏页回写卡顿：内存脏页积压到阈值后，写线程被内核限速回写，表现为周期性写延迟尖峰。辅查：

```bash
grep -E 'Dirty|Writeback' /proc/meminfo   # 脏页与正在回写量;持续高位说明回写跟不上写入
cat /proc/pressure/io                     # PSI:IO 压力, some/full avg10 持续高位=任务在等 IO(内核 4.20+)
```

⚠️ `/proc/pressure/io` 需内核开启 PSI（多数发行版默认开，容器内可能不可见）；看不到时回 iostat+await 判读，不要因缺指标停摆。

---

### 15.7 日志与 dump 治理清单（防自己写满自己）

Java 服务磁盘事故大半是自产自销，上线前逐项核对：

| 项 | 要求 | 失守形态 |
|----|------|----------|
| 应用日志轮转 | 大小+保留天数双上限，总量封顶 | 单文件无限涨 / 按天轮转但保留 365 天 |
| GC 日志轮转 | `-Xlog:gc*:file=...:filecount=N,filesize=...` 配轮转（JDK 9+ 统一日志写法，见 12 章） | 无轮转长写，数月后打满 |
| heap dump 目录 | 独立分区/卷、保留份数上限、过期清理 | OOM 反复触发 dump 叠罗汉，二次事故 |
| JFR/诊断文件 | 录制限时长、落盘目录有配额、事后清理 | 常开录制写满 /tmp |
| 容器日志 | 运行时日志轮转（max-size/max-file 或等价配置） | 容器 json 日志无限涨打满宿主机 |
| 磁盘水位告警 | 分区使用率 + inode 使用率双告警，留处置余量 | 100% 才发现，无腾挪空间抓现场 |

止血顺序（已打满时）：先截断/清理可再生文件（日志、旧 dump）恢复写入 → 确认服务恢复 → 再查增长源与轮转配置。⚠️ 清理前留样：事故时间段日志与最近一份 dump 是复盘证据，全删等于自毁现场（00 章止血先留现场原则在此同样成立）。

---

### 15.8 易混淆三件套：fd 上限、端口耗尽、线程上限

三者报错相近、处置完全不同，先按原文分流再动手：

| 报错原文 | 本质 | 确认命令 | 处置方向 |
|----------|------|----------|----------|
| `Too many open files` | 进程 fd 达 RLIMIT_NOFILE | §15.4 计数对照 limits | 查泄漏/调上限 |
| `Cannot assign requested address` | 本地临时端口耗尽（大量 TIME-WAIT 占端口） | `ss -tan state time-wait \| wc -l`；`cat /proc/sys/net/ipv4/ip_local_port_range` | 连接复用/连接池、缩短 TIME-WAIT 占用、扩端口范围（需评估） |
| `unable to create new native thread` | 线程数/native 内存上限 | 08 §8.4 线程名统计 | 查线程来源，勿加 -Xmx |

Java 侧辅助定位 fd 泄漏：OS 层聚合（§15.4）先定类，再回代码找未关闭路径——重点查异常分支漏关、连接池借还不对称、每请求新建客户端不复用。堆 dump 里同类流/连接对象数量与 fd 涨幅对齐，可作举证；但不要一上来就抓 dump，fd 计数曲线+聚合特征通常已足够定性。

⚠️ 调 `ip_local_port_range`、TIME-WAIT 相关 sysctl 属整机级变更，需评估对同机其他服务的影响并走变更流程，不要在事故中随手改。

---

## 常见误区

| 误区 | 正确认知 |
|------|----------|
| load 高就是 CPU 不够 | load 含 D 状态；wa 高时加 CPU 无用，先查磁盘（§15.1） |
| %util 100% = 磁盘瓶颈实锤 | 多队列 SSD 100% 仍可扩吞吐；与 await/aqu-sz 联合判读（§15.2） |
| rm 掉大日志空间就回来了 | 进程 fd 未关时空间不释放；截断或重启进程（§15.3） |
| df 满但 du 找不到大文件 = df 错了 | deleted 未关文件或 inode 耗尽，分别查 lsof +L1 与 df -i |
| Too many open files 调大 ulimit 就好 | 单调涨是泄漏，调上限只推迟事故；先聚合定位（§15.4） |
| shell 里 ulimit -n 就是进程上限 | 以 /proc/$PID/limits 为准；systemd/容器配置与 shell 无关 |
| dump 放哪都行 | dump 与日志/数据分分区+保留上限，否则 OOM 时二次打满磁盘 |

---

## 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 load 高但 CPU 不高，怎么查？** load 含 D 状态；看 wa 与 iostat await/%util 定性 IO，再 df/du/lsof 分流打满与设备慢（§15.1、§15.2）。追问 %util 陷阱：多队列设备 100% 不等于瓶颈，await 才是排队证据。
- **Q2 df 显示满、du 找不到大文件？** deleted 但 fd 未关（lsof +L1）或 inode 耗尽（df -i）；处置截断/重启进程、清理小文件（§15.3）。
- **Q3 Too many open files 排查顺序？** 数 fd 对照 /proc/$PID/limits → 按目标聚合分 socket/文件/pipe → 单调涨判泄漏定位未关路径，调上限只止血（§15.4）。追问 CLOSE-WAIT 多：对端已关、本地未 close。
- **Q4 日志轮转 copytruncate vs rename？** 前者不重启但有丢日志窗口，后者需进程重开文件、无窗口；裸 rm 在写文件会造成 deleted 占空间（§15.3）。

---

## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| load 构成 | R+D 两类线程；磁盘卡死时 load 高、CPU 低 |
| iostat 首行 | 自启动平均，丢弃；await 看排队、%util 不能单独立罪 |
| iowait 判读 | wa 高+await 高才是 IO 瓶颈；单 wa 高可能只是少量慢请求 |
| 打满三步 | df -h 定分区 → du -xhd1 下钻 → 对不上查 lsof +L1 deleted 文件 |
| inode 耗尽 | df 有空间仍 No space left 查 df -i；海量小文件是元凶 |
| 删文件不释放 | fd 未关空间不回；截断 `: > file` 或重启进程 |
| fd 计数 | ls /proc/$PID/fd 对照 /proc/$PID/limits，不看 shell ulimit |
| fd 泄漏判读 | 单调涨=泄漏；按 socket/REG/pipe 聚合定位；调上限只止血 |
| dump/日志治理 | 轮转双上限、保留份数、与数据分分区，防自己写满自己 |
| IO vs CPU 假死 | wa/D 状态/await 高 vs us 高/栈顶业务帧，第一动作完全不同 |

---

## 本章出处

- Linux man-pages：iostat(1)、lsof(8)、proc(5)（/proc/$PID/fd 与 limits）、getrlimit(2)（RLIMIT_NOFILE 语义）
- sysstat 官方文档（iostat 扩展列定义，github.com/sysstat/sysstat）
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；设备 await 基线随介质与云盘规格差异大，以自有基线为准。

---

---

# 13 · 附录：版本事实与参考资料

> 主讲版本：JDK 8/11/17/21/25 为主基线，JDK 26/27 条目单列并标注核实状态；核实日期：2026-12-21（条目级日期见正文）

> **本章定位**：手册中所有版本号、JEP 编号、工具版本的核实记录与来源索引。事实采集时间 **2026-08-25**，由联网调研子代理逐条核对原始出处（OpenJDK JEP 页面、GitHub Releases API、官方文档）。**2026-12-08 复核**：期间 JDK 27（2026-09-15 GA）、Arthas 4.3.6、async-profiler 4.6 已发布，附录中相应条目已更新；未重新核实的条目仍以 2026-08 采集值为准。

---

### 13.1 JDK 发布节奏

- 6 个月一个 Feature Release 自 **JDK 9（2017-09）** 起，Mark Reinhold 提案生效。来源：mreinhold.org/blog/forward-faster（经 Wikipedia Java version history 页交叉引用）。
- LTS 版本：**8 / 11 / 17 / 21 / 25**。
- JDK **27** 于 **2026-09-15 GA**（[openjdk.org/projects/jdk/27](https://openjdk.org/projects/jdk/27)），其默认行为变化见 13.2（[JEP 523](https://openjdk.org/jeps/523)、[JEP 534](https://openjdk.org/jeps/534)）与本附录各表；JDK 26 相关事实本次未逐条复核（未核实）。
- Oracle 对个人/开发用途无限期提供 JDK 8 免费公开更新；商业 Premier Support 延续至 2030+。第三方发行版（Eclipse Temurin 等）免费支持至少到 2026 年以后。

### 13.2 GC 演进大事记（JEP 均已逐一核对 openjdk.org）

| 收集器 | 引入 | 关键里程碑 |
|--------|------|-----------|
| Parallel GC | JDK 1.4 时代逐步成型 | JDK 8 默认（server class）；[JEP 366](https://openjdk.org/jeps/366)(14) 废弃 ParallelScavenge+SerialOld 组合 |
| CMS | JDK 1.4 | [JEP 291](https://openjdk.org/jeps/291)(**9**) 废弃 → [JEP 363](https://openjdk.org/jeps/363)(**14**) 移除源码 |
| G1 | JDK 7u4 官方支持 | [JEP 248](https://openjdk.org/jeps/248)(**9**) 成为 server 默认；[JEP 423](https://openjdk.org/jeps/423)(22) Region Pinning；[JEP 475](https://openjdk.org/jeps/475)(24) Late Barrier Expansion；**[JEP 523](https://openjdk.org/jeps/523)(27) 全环境默认** |
| ZGC | [JEP 333](https://openjdk.org/jeps/333)(**11**, Experimental, Linux/x64) | [JEP 377](https://openjdk.org/jeps/377)(**15**) 转正；[JEP 439](https://openjdk.org/jeps/439)(**21**) 分代 ZGC；[JEP 474](https://openjdk.org/jeps/474)(**23**) 分代为默认模式；[JEP 490](https://openjdk.org/jeps/490)(**24**) 删除非分代形态 |
| Shenandoah | [JEP 189](https://openjdk.org/jeps/189)(**12**, Experimental) | 不在 Oracle JDK 构建；[JEP 379](https://openjdk.org/jeps/379)(**15**) 转正；[JEP 404](https://openjdk.org/jeps/404)(24) 分代实验；[JEP 521](https://openjdk.org/jeps/521)(**25**) 分代转正但默认仍单代；**[JEP 535](https://openjdk.org/jeps/535)(28) 默认改分代并废弃 `satb`** |
| Epsilon | [JEP 318](https://openjdk.org/jeps/318)(**11**, Experimental) | No-Op GC，测试用 |

**各版本默认 GC**：8 = Parallel；**9–27 = G1**（[JEP 248](https://openjdk.org/jeps/248)；JDK 27 起 [JEP 523](https://openjdk.org/jeps/523) 使其在所有环境成为默认，覆盖原先选 Serial 的受限场景）。ZGC/Shenandoah 从不自动成为默认；「分代 ZGC 默认」仅指启用 UseZGC 后的内部形态，JDK23 起。

### 13.3 类加载相关版本事实

| 事件 | 版本 | 出处 |
|------|------|------|
| PermGen 移除，元数据入 Metaspace | JDK 8（[JEP 122](https://openjdk.org/jeps/122)） | [openjdk.org/jeps/122](https://openjdk.org/jeps/122) |
| 字符串常量池移入堆 | JDK 7 | HotSpot 变更说明 |
| 偏向锁默认禁用并废弃 | JDK 15（[JEP 374](https://openjdk.org/jeps/374)） | [openjdk.org/jeps/374](https://openjdk.org/jeps/374) |

### 13.3.1 flag 与诊断命令沿革（正文引用事实）

| 事实 | 版本 | 出处 |
|------|------|------|
| 分代 ZGC 启用 flag `-XX:+ZGenerational`：JDK21 须显式开启（只写 UseZGC 仍是非分代），23 起分代默认，24 移除非分代形态 | 21 / 23 / 24 | [JEP 439](https://openjdk.org/jeps/439)、[JEP 474](https://openjdk.org/jeps/474)、[JEP 490](https://openjdk.org/jeps/490) |
| Shenandoah 分代：JDK24 实验、25 转正但默认仍单代，分代需 `-XX:ShenandoahGCMode=generational` | 24 / 25 | [JEP 404](https://openjdk.org/jeps/404)、[JEP 521](https://openjdk.org/jeps/521)（转正见 [JEP 379](https://openjdk.org/jeps/379)，JDK15） |
| `jcmd GC.class_stats`：JDK14 弃用、JDK15 移除；JDK8 需 `-XX:+UnlockDiagnosticVMOptions` 且默认请求 Full GC。11+ 主用 `VM.metaspace`（JDK11+）+ `VM.classloader_stats` / MAT | 14 / 15 | JDK-8235334（弃用）、JDK-8232759（移除） |
| `Unsafe.allocateMemory` 的 NMT 分类：JDK8 记 Internal，JDK11+ 记 Other | 11 | JDK-8199752 |
| `ExitOnOutOfMemoryError` 在 JDK21 不覆盖 `Direct buffer memory` 与 `unable to create new native thread` 两类 OOME | 21 | JDK-8257790 |
| `-XX:+PrintSafepointStatistics` JDK11 废弃、后续移除，JDK9+ 用 `-Xlog:safepoint` | 11 | 统一日志框架（JEP 158）迁移 |

### 13.4 容器感知事实

- JDK 10 引入完整容器感知：**JDK-8146115**（Improve docker container detection and resource configuration usage，Fix Version 10）落地 CPU quota/cpuset 与内存 limit 识别，`UseContainerSupport` 默认开启。**注意：[JEP 298](https://openjdk.org/jeps/298) 是 *Remove Demos and Samples*（JDK 9），与容器感知无关**，旧版附录曾误挂该编号；
- Backport 至 **8u191**（回移单 JDK-8207352）：从此 8u191+ 在容器内默认正确读取 cgroup CPU/内存限制；
- **8u131–8u190** 仅「可选」内存感知：JDK-8170888 实验性 `UseCGroupMemoryLimitForHeap`，需 `-XX:+UnlockExperimentalVMOptions -XX:+UseCGroupMemoryLimitForHeap` 手工开启，CPU 仍不感知；
- **≤8u121** 完全不感知——容器化事故高发版本线。

### 13.5 工具版本现状（GitHub Releases API 核实，初核 2026-08 / 复核 2026-12-08）

| 工具 | 最新版本 | 核实日期 | 要点 |
|------|---------|----------|------|
| Arthas ([alibaba/arthas](https://github.com/alibaba/arthas/releases)) | arthas-all-**4.3.6**（2026-12-01 发布），Apache 2.0 | 2026-12-08（`/releases` 列表首项） | watch/trace/tt/profiler/heapdump/vmtool/thread 等核心命令齐全；内置 async-profiler 升至 4.6；安装 `curl -O https://arthas.aliyun.com/arthas-boot.jar` |
| async-profiler ([async-profiler/async-profiler](https://github.com/async-profiler/async-profiler/releases)，原 jvm-profiling-tools/ 已 301 迁移) | **v4.6**（2026-10-19 发布） | 2026-12-08（`/releases/latest`） | 启动器已更名 **asprof**（旧 profiler.sh 弃用）：`asprof -d 30 -f flamegraph.html <PID>`；输出支持 collapsed/flamegraph/tree/text/jfr |
| Eclipse MAT | 社区版持续更新（未逐版核对） | 未核实 | Dominator tree/Duplicate Classes/Class Loader Explorer 为排障三宝 |
| VisualVM | visualvm.github.io 持续发布（未逐版核对） | 未核实 | GitHub 发行渠道 |
| JFR/JMC | 随 JDK 内置；JMC 独立发版（未逐版核对） | 未核实 | 生产常驻推荐 default profile |

### 13.6 案例与资料来源索引

| 资料 | 用途 | 章节 |
|------|------|------|
| 陈树义《一个正则表达式引发的血案》(zhuanlan.zhihu.com/p/38229530) | ReDoS 案例 | 07/11 |
| 美团技术团队博客 tech.meituan.com（G1 问题、线程池实践、超时治理等系列） | GC/案例素材 | 06/08/11 |
| HeapDump 性能社区 heapdump.cn（MAT/Metaspace/泄漏系列） | 内存类案例 | 04/09/11 |
| 阿里《Java 开发手册》（嵩山版及后续） | 线程池规约、编码防线 | 08/12 |
| Tomcat wiki《Memory Leaks - ClassLoader leaks》 | 类加载器泄漏 | 09/11 |
| OpenJDK JEP 索引 openjdk.org/jeps/* | 全部版本事实 | 05/12/13 |
| Oracle《Java SE Support Roadmap》 | 支持周期 | 13 |

> 来源颗粒度说明：本表是**站点级**索引，不逐篇列文章链接；11 章仅案例 1 附具体文章链接，其余各案为公开社区案例的综合（见 11.1「来源口径」），暂无可逐条核验的单一出处。Oracle 支持周期（13.1）本次未重新核实（页面 403/SSL 阻断），标注为**未核实**。

> 核实方法说明：版本号与发布日期以 **api.github.com/repos/*/releases/latest** 与 openjdk.org/jeps/<N> 的 Release 字段为准；文档类内容经官方站点直接抓取或 r.jina.ai 代理阅读。**本附录只对已标注来源与核实日期的条目负责**：JEP 编号、发布日期与工具版本均已逐条核对（初次 2026-08，关键条目 2026-12-08 复核）；未重新核实的条目显式标注「未核实」，案例来源为公开社区综合（见 13.6）。

---

### 13.7 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 节奏与 LTS | 2017-09 起半年一发；LTS=8/11/17/21/25 |
| 默认 GC 分界 | 8=Parallel，9+=G1（[JEP 248](https://openjdk.org/jeps/248)） |
| CMS 生卒 | 1.4 诞生 → 9 废弃([JEP 291](https://openjdk.org/jeps/291)) → 14 移除([JEP 363](https://openjdk.org/jeps/363)) |
| ZGC 三级跳 | 11 实验→15 正式→23 分代默认([JEP 333](https://openjdk.org/jeps/333)/[377](https://openjdk.org/jeps/377)/[439](https://openjdk.org/jeps/439)/[474](https://openjdk.org/jeps/474)) |
| 偏向锁终点 | JDK15 默认禁用废弃（[JEP 374](https://openjdk.org/jeps/374)），旧结论勿再用 |
| PermGen 终点 | JDK8 移除（[JEP 122](https://openjdk.org/jeps/122)），字符串池 7 已入堆 |
| 容器感知分界 | JDK10 原生(JDK-8146115)，backport 到 8u191；8u131 起另有实验性内存感知；[JEP 298](https://openjdk.org/jeps/298) 与此无关 |
| JDK 27 新默认 | [JEP 523](https://openjdk.org/jeps/523) 全环境默认 G1、[JEP 534](https://openjdk.org/jeps/534) 紧凑对象头默认化；26/27 其余事实未逐条复核 |
| asprof 更名 | async-profiler v4.x 启动器叫 asprof，profiler.sh 已弃用 |


## 本章出处

- [OpenJDK JEP 索引](https://openjdk.org/jeps/)
- 各条目内链的 JEP 页面与 GitHub Releases 页；标注「未核实」的条目不在已核实范围内
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---
