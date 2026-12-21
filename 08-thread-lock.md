
[⬅️ 上一章](07-cpu-hot.md) · [📖 返回目录](README.md) · [➡️ 下一章](09-classloading-metaspace.md)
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

[⬅️ 上一章](07-cpu-hot.md) · [📖 返回目录](README.md) · [➡️ 下一章](09-classloading-metaspace.md)
