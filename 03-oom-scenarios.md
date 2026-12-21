
[⬅️ 上一章](02-memory-regions.md) · [📖 返回目录](README.md) · [➡️ 下一章](04-memory-leak.md)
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
    H3 --> CLS["GC.class_stats+MAT重复类→09章"]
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

> ⚠️ **边界与二次故障**：① `ExitOnOutOfMemoryError` 对 Java 层抛出的 OOME（如 Direct buffer memory）是否触发取决于抛出路径，不要假设容器一定靠它重建，须实测并配合探针/编排策略；② `CrashOnOutOfMemoryError` 的 core 仅在 `ulimit -c` 允许时产生，且 core 可达数十 GB；③ HeapDumpOnOOM 本身有停顿、可能打满磁盘造成二次故障，dump 含敏感数据须落持久卷并走合规传输/留存；④ 需要自定义钩子时另有 `-XX:OnOutOfMemoryError=<cmd>`（高危可执行命令，命令内容须严格审计）。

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
jcmd $PID VM.metaspace              # committed/used 绝对值(判据看这个,不看 jstat M 列百分比)
jstat -gcutil $PID                  # M 列仅作趋势参考(used/committed)
# ⚠️ GC.class_stats 默认请求 Full GC,大堆慎用、切勿定时轮询;JDK8 需启动加
#    -XX:+UnlockDiagnosticVMOptions,JDK9+ 已移除该限制
jcmd $PID GC.class_stats | head -50   # 看类数量与元数据分布(单次执行)
jcmd $PID GC.class_histogram -all | head   # 实例级直方图(-all 不触发 FGC,含垃圾)
# 关键证据:类的数量是否持续增长——用 VM.metaspace/类计数低频采样,不要 watch class_stats(每分钟一次 FGC)
for i in 1 2 3; do jcmd $PID VM.metaspace | head -5; sleep 60; done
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
    Q1 -->|"不确定"| N3["pmap -x PID观察anon块增长<br/>NMT Internal分类对比"]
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

**Q1：七种 OOM 分别是什么？哪些调堆有用哪些没用？**

答：heap space（堆满）、GC overhead limit（堆空转前兆）——调堆可能缓解容量型，泄漏型无效；Metaspace 与 Compressed class space（类元数据）——调各自上限或修动态类生成，调堆无用；unable to create new native thread——查线程数与 ulimit/cgroup，与堆无关；Direct buffer memory——调 MaxDirectMemorySize 或修 ByteBuf 释放；Requested array size exceeds VM limit——纯代码 bug，任何参数都救不了。以上七种之外，mmap failed 属 native 申请失败、signal 类属 JVM crash（按 §3.9 的 hs_err + Problematic frame 处理），都不是 OOM 后缀。口诀：先读后缀再定器官，堆外类（thread/direct/native）调堆全是徒劳。

**Q2：HeapDumpOnOutOfMemoryError 的 dump 为什么有时拿不到？（追问：ExitOnOutOfMemoryError 和 CrashOnOutOfMemoryError 选哪个？）**

答：三种情况拿不到：①OOM 发生在 native 申请路径（thread/direct 类），JVM 直接失败没走到 dump 逻辑；②磁盘不够或 HeapDumpPath 不可写；③多个线程连环 OOM 时 dump 竞争或被运维脚本抢先 kill -9。追问：容器环境选 Exit——它以退出码 3 干净退出（os::_exit(3)，不产 core/hs_err），K8s 按策略重建，可与 HeapDumpOnOutOfMemoryError 组合先落盘再退；Crash 则是 core dump（可能数十 GB）+ hs_err，适合需要 native 层证据的疑难杂症，平时开着容易撑爆节点磁盘。

**Q3：线上 Groovy 脚本功能上线一周后 Metaspace 报警，怎么定位和根治？（追问：为什么每个脚本都会生成新类？）**

答：定位三步：①jstat 看 M 列趋势确认持续上涨；②`jcmd GC.class_stats` 或 MAT 按 ClassLoader 分组，看到几百个 GroovyClassLoader 各挂一批 `ScriptXXXX` 类即实锤；③代码审计脚本执行入口。根治：脚本内容做哈希缓存，相同源码复用同一 CompiledClass；Loader 用完显式关闭并解除静态引用；给 MaxMetaspaceSize 设合理上限让问题尽早暴露而非拖到 OOM。追问：Groovy 每次编译都生成新的类名（Script1、Script2…）挂在新建的 GroovyClassLoader 下；类卸载要求 ClassLoader 整体不可达，只要有一个 Script 类还被引用，整个 loader 及其全部元数据都无法回收，于是每跑一次涨一块。

**Q4：unable to create new native thread 时堆内存很充足，为什么？（追问：Xss 调小有什么副作用？）**

答：因为线程创建消耗的是 OS 资源而非堆：每个线程要在进程地址空间映射一块栈（Xss 大小）+ 内核 task_struct 等；限制来自 max user processes/ulimit、cgroup pids.max、pid_max 或剩余可映射内存——堆空闲与此无关。追问：Xss 从 1M 降到 512k 可让同等限额下容纳翻倍线程，但栈变浅后深层递归、深调用链框架（AOP 层叠）更容易 StackOverflowError；正确姿势是先治理线程数（池化复用、虚拟线程），实在降不了再缩栈并压测验证最深栈深。

**Q5：Netty 服务周期性 Direct buffer memory 报错但找不到 LEAK 日志，为什么？（追问：怎么在不升级的情况下增强检测？）**

答：三个可能：①默认 SIMPLE 级别只抽样约 1%，低频泄漏大概率漏报；②泄漏发生在 Pooled allocator 的切片归还路径，检测器只在 GC 回收时才报告，间隔长；③报错可能是瞬时峰值超限（如大流量突刺批量分配），并非泄漏。追问：临时把 `-Dio.netty.leakDetection.level=advanced`（或 paranoid 于灰度实例）加上并保留 access record 输出，同时用 Arthas 在线查 `PlatformDependent.usedDirectMemory()` 观察水位斜率；若确认是突刺型，调大 MaxDirectMemorySize 并给写入侧加背压。

**Q6：为什么说 GC overhead limit exceeded 是 heap space 的前兆而不是独立疾病？**

答：触发条件是 GC 时间占比 >98% 且回收率 <2%，这描述的是「堆里几乎全是活对象」的状态——离真正的 heap space 只差一次分配。两者的 dump 高度相似，根因集也一致（泄漏或容量不足）。区别只是 JVM 在彻底失败前主动拉了个警报：此时介入成本最低（还能响应摘流量、dump），等 heap space 抛出时往往已伴随 FGC 风暴影响全链路。所以看到它应该按 heap space 的完整流程处理，而不是简单调参消音。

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
- [JEP 416](https://openjdk.org/jeps/416)（reimplement reflection，DirectBuffer 相关背景）
- OpenJDK Bug Database（bugs.openjdk.org）中正文引用的 JDK- 编号条目
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

[⬅️ 上一章](02-memory-regions.md) · [📖 返回目录](README.md) · [➡️ 下一章](04-memory-leak.md)
