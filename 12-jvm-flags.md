
[⬅️ 上一章](11-production-cases.md) · [📖 返回目录](README.md) · [➡️ 下一章](14-virtual-threads.md)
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

[⬅️ 上一章](11-production-cases.md) · [📖 返回目录](README.md) · [➡️ 下一章](14-virtual-threads.md)
