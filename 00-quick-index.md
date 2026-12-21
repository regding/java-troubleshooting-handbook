
[📖 返回目录](README.md) · [➡️ 下一章](01-methodology-toolbox.md)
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

[📖 返回目录](README.md) · [➡️ 下一章](01-methodology-toolbox.md)
