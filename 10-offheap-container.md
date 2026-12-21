
[⬅️ 上一章](09-classloading-metaspace.md) · [📖 返回目录](README.md) · [➡️ 下一章](11-production-cases.md)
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
#   Internal / Other (DirectBuffer 计入这里)
#   Class (元空间)
#   Thread (栈)
#   Code (JIT)
# diff 模式看增量:jcmd PID VM.native_memory baseline 后过段时间再 diff
```

> 注意：Netty 池化分配走 `Unsafe.allocateMemory`，**会被 NMT 记账**（Internal 分类），RSS 涨时 Internal 通常会涨——Internal 不动不能排除 Netty，要结合 usedDirectMemory 判读；NMT 真正看不到的是 JNI 自行 malloc/mmap 的内存。NMT 干净而 RSS 涨 = 嫌疑转向 JNI/native 库。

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
| DirectBuffer 泄漏 | NMT Internal/Other 增长；`Bits.reserveMemory` 相关栈 | MAT dump 查 `java.nio.DirectByteBuffer` 实例总量与保留对象 |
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

Netty 是堆外问题最大来源，单独展开。**PooledByteBufAllocator** 默认开启，内存走 `PlatformDependent.usedDirectMemory()` 记账（受 `-Dio.netty.maxDirectMemory` 控制，0 表示跟随 JVM Bits 记账）。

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
| NMT 能看到所有 native 内存 | JNI 自行 malloc/mmap 绕过记账；但 Netty Unsafe.allocateMemory 会进 NMT Internal，Internal 不动不能排除 Netty |
| RSS 大就是泄漏 | glibc arena/一次性映射也撑大 RSS；先看斜率再定性 |
| 老 JDK 在容器里没问题 | ≤8u121 完全不感知 cgroup、GC 线程按宿主机核数膨胀；8u131–8u190 还要手工开实验性内存感知；至少升 8u191+ |
| CPU 用率不高就没瓶颈 | CFS quota 下 throttling 时使用率反而不饱和；看 nr_throttled |
| Netty LEAK 日志可以忽略 | 每条都是真实的释放遗漏；量大后直接演化为 DirectMemory OOM |

---

### 10.7 面试题精选（含追问）

**Q1：容器里的 Java 服务频繁被杀（退出码137），排查思路？（追问：怎么预防而不是事后救火？）**

答：137=SIGKILL，先看 kubectl events 与 cgroup v2 `memory.events` 的 oom_kill 计数，确认 OOMKilled 而非人为 kill -9/探针杀（容器内通常无 dmesg 权限）。然后算账：对比 limit 与进程 RSS 构成——jcmd VM.native_memory 分账（堆/元空间/栈/CodeCache/Direct），缺 NMT 就用 pmap 画像。三种结局：Xmx 占比过大→降到 MaxRAMPercentage=75；堆外泄漏→四板斧定位（NMT/pmap/Netty检测/MAT）；峰值瞬时超限→扩 limit 或限流。追问：预防三件套：①MaxMetaspaceSize/MaxDirectMemorySize 全部显式封顶，消灭「默认无界」；②working set 监控告警设在 limit 的 80%；③压测覆盖峰值流量并验证 RSS 平台期，上线前就知道真实水位。

**Q2：Direct memory OOM 的原理？-XX:MaxDirectMemorySize 到底限制了什么？（追问：System.gc() 和它有什么关系？）**

答：DirectByteBuffer 分配时向 `Bits.reserveMemory` 申请额度，超过 MaxDirectMemorySize 时先主动 `System.gc()` 尝试回收已废弃的 Buffer（仅 Reference 清理），仍不够则抛 `OutOfMemoryError: Direct buffer memory`。它只限制 java.nio 的 Bits 记账通道；Netty 有自己的计数（io.netty.maxDirectMemory），JNI 库完全不在此列。追问：正因分配失败会触发 System.gc()，禁用 `-XX:+DisableExplicitGC` 后这个兜底失效，DirectBuffer 回收只能等 RMI/其他路径的 GC，堆外更容易先炸——这就是「加了 DisableExplicitGC 反而堆外 OOM」经典事故的机理；正确做法是 `-XX:+ExplicitGCInvokesConcurrent` 让显式 GC 走并发回收。

**Q3：什么是 CPU throttling？为什么 CPU 使用率 60% 还会有性能问题？（追问：怎么一劳永逸解决？）**

答：cgroup CFS 对容器限速：period（默认100ms）内累计运行时间不得超过 quota=limit×period。突发多线程瞬间耗尽 quota，其余时间整组线程被 throttle 冻结——表现为 RT 毛刺而平均使用率不高。确认看 cpu.stat 的 nr_throttled/nr_periods 比例与毛刺时间对齐。追问：「一劳永逸」分两层：资源层调大 limit 或去 limit 留 request；应用层控制容器内并行度（线程池、连接数与配额匹配）。没有银弹——quota 本质是可用资源上限，任何方案都是在「资源够不够」和「突发削峰」之间做工程取舍。

**Q4：Netty 的 ByteBuf 为什么要有引用计数？和 JVM GC 什么关系？（追问：leak detection 原理是什么？）**

答：ByteBuf 是堆外内存的直接包装，GC 只管 Java 对象壳，native 内存要等 Cleaner/引用回收链兜底才释放——延迟不可控且依赖 GC 时机。引用计数把释放时机交给代码显式控制：retain()+1，release()-1 归零即归还内存池，确定性高、复用率高。追问：leak detection 用的是**弱引用**：Netty 的 `DefaultResourceLeak` 继承 `WeakReference<Object>` 并挂到一个 `ReferenceQueue` 上，Buf 创建时登记、访问时 `record()` 记录访问栈，GC 回收后引用入队、检查 refCnt 是否已归零——未归零说明「对象都没了还没释放」，随 `close()`/入队清理并报告 RECENT/ADVANCED 等级的访问记录堆栈帮定位遗漏点（`PhantomReference` 不是常规泄漏追踪机制）；paranoid 级全量追踪故开销大，仅排障开。

**Q5：如何估算一个 Java 微服务的容器内存规格？（追问：给出参数模板。）**

答：五步：①确定堆：MaxRAMPercentage=75%×目标limit；②累加固定项：Metaspace(封顶256m)+CodeCache(240m)+线程栈(线程数×512k)+DirectBuffer(封顶)；③预留 GC 工作集与碎片 ~15%；④压测验证 RSS 平台期不超过 limit×85%，留告警缓冲；⑤写进部署模板并加 working set 告警。追问模板：`-XX:MaxRAMPercentage=75 -XX:MaxMetaspaceSize=256m -XX:MaxDirectMemorySize=512m -Xss512k -XX:+UseG1GC`，limit=预期峰值RSS×1.25，同时确保 JDK ≥8u191。

---

### 10.8 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 进程内存构成 | 堆+元空间+栈+CodeCache+GC开销+DirectBuffer+JNI；Xmx 只管第一项 |
| RSS 公式 | 上限估算≈Xmx+Meta上限+线程数×Xss+CodeCache+Direct上限（reserved 当 RSS 会高估）；limit 按实测 working set 峰值留余量 |
| 137 处理链 | events/memory.events 先分 OOMKilled/人工/探针 → 算账分摊 → 封顶无界项 → 泄漏另查 |
| 容器感知分界 | ≤8u121 不感知；8u131–8u190 仅实验性内存感知(需手工开)；8u191+(JDK-8146115 回移)/JDK10 起完整感知；ActiveProcessorCount 应急 |
| MaxRAMPercentage | 容器首选而非写死 Xmx；75% 给堆外留活路 |
| NMT 边界 | summary/detail 分账，baseline/diff 看增量；Netty Unsafe 分配进 Internal，看不到 JNI 自行 malloc/mmap；只能启动时开启 |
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

[⬅️ 上一章](09-classloading-metaspace.md) · [📖 返回目录](README.md) · [➡️ 下一章](11-production-cases.md)
