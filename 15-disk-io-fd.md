
[⬅️ 上一章](14-virtual-threads.md) · [📖 返回目录](README.md) · [➡️ 下一章](13-appendix-references.md)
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

[⬅️ 上一章](14-virtual-threads.md) · [📖 返回目录](README.md) · [➡️ 下一章](13-appendix-references.md)
