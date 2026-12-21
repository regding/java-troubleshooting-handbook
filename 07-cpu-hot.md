
[⬅️ 上一章](06-gc-tuning.md) · [📖 返回目录](README.md) · [➡️ 下一章](08-thread-lock.md)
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

[⬅️ 上一章](06-gc-tuning.md) · [📖 返回目录](README.md) · [➡️ 下一章](08-thread-lock.md)
