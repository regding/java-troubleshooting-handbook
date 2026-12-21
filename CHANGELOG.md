# 更新日志

## 2026-12-21 · 合并后复核修复

- 05/06 章 IHOP 口径与面试库对齐：官方定义为老年代容量百分比（非整堆），自适应依据并发标记耗时与老年代分配速率（非停顿目标）。


本手册的版本事实以 [13 章附录](13-appendix-references.md) 的核实记录为准；标注「未核实」的条目不在已核实范围内。

## 2026-12-21 · Review 反馈修复（Hermes 复核）

- P0：`GC.class_stats` 全库标注仅 JDK 8–13（14 弃用、15 移除，JDK-8235334/8232759），11+ 主用 `VM.metaspace`（JDK11+，JDK8 回退 `jstat -gc` MC/MU）+ `VM.classloader_stats`/MAT；Netty NMT 分类改 JDK8 Internal / JDK11+ Other（JDK-8199752），判据看 Other+detail 栈；137 判读漏改处统一先查 events+`memory.events`；00 章 A1/A2 交叉链接与黄金五分钟脚本输出落文件修正；`ExitOnOutOfMemoryError` 写明 JDK21 不覆盖 Direct buffer/native thread 两类（JDK-8257790）；泄漏模式改非排名口径；13 章附录新增 flag/诊断命令沿革小节。
- P1：修复 13 章四处嵌套畸形 JEP 链接、ZGC 速查行 JEP 补链接、11 章 §13.6 锚点、03 章 JEP 416 出处说明；`tools/qa_check.py` 新增外链语法/括号平衡校验；`tools/merge.py` 头部正则收窄，合并版保留 CC BY 4.0 署名与许可链接。
- P2：DisableExplicitGC 机理补进 10 §10.5 正文（指针同步）；retained/支配树概念定义补进 04 §4.4；03 Q2、12 Q4 指针修正；PrintSafepointStatistics 废弃警告补回 05 §5.3/12 §12.2；01 Q7 临时参数回滚时间点补回。
- P3：15 章 fd 聚合 sed 归一化、D 状态改线程级 `ps -eLo`；14 章调度器默认值公式修正、JDK25 dump 死锁信息边界（JDK-8356870）；00 章标题改「五张症状决策流程图」。

## 2026-12-21 · P3 拓展（追加章）

- 新增 [14 章 · 虚拟线程排查](14-virtual-threads.md)：传统 dump 看不见虚拟线程与 `Thread.dump_to_file -format=json`（JDK 21+，21–24 无锁信息需配 `Thread.print -l`、25 起含锁信息）、pinning 版本分界（JDK 21–23 synchronized pin，JEP 491 于 JDK 24 修复，`jdk.tracePinnedThreads` 24 已移除）与 JFR `jdk.VirtualThreadPinned` 检测、carrier 饥饿、ThreadLocal/ScopedValue、连接池与限流配合、假死流程。
- 新增 [15 章 · 磁盘 IO 与文件描述符](15-disk-io-fd.md)：iostat await/%util/iowait 判读、磁盘打满（du 下钻、deleted 未关文件、inode 耗尽）、`Too many open files` 计数聚合与泄漏定位、日志/dump 轮转治理、IO 假死与 CPU 假死区分、fd/端口/线程上限三件套分流。
- 阅读顺序与合并顺序：14/15 为追加章（编号不重排），阅读与合并版顺序为 00–12 → 14 → 15 → 13 附录；`tools/merge.py` 已改此顺序（附录置最后）。00 章新增 D7/D8 与 F 类症状路由，08/07 章加指向 14/15 章的小节。

## 2026-12-21 · P2 去重收敛

- 权威源确立：README 与 00 章明确本手册为 JVM 生产排查事实权威源，面试答题框架见姊妹库 java-interview-prep 第 33 章并回链本手册，两库不一致以本手册为准。
- 面试题精选瘦身：11 章面试题节由每章 24–32 行压缩至 11–13 行，与正文重复的答案改为一句话骨架+正文节号指向，保留追问要点与正文未覆盖的独有信息（如止血权衡、SDK 泄漏举证）。
- 跨章去重：DisableExplicitGC 权威讲解收敛至 10 §10.5（06/12 章面试题改指向该节）、安全点收敛至 05 §5.3、retained/支配树收敛至 04 §4.4；各章流程内的 ⚠️ 短警告（heap_dump、GC.class_stats 等）保留不删。

## 2026-12-21 · P0 纠错 + P1 溯源

- P0 纠错：修复一批命令/参数/事实硬错误（`GC.class_stats` 默认触发 Full GC 的警告、火焰图方向、jstack `-l`、NMT 与 Netty 直接内存关系、cgroup v2 路径与字段、已移除 JVM 参数的版本限定、G1/ZGC 分代默认值等），危险操作补前置条件与警告，11 章案例口径改「典型故障场景」并标注示意数字。
- P1 溯源：每章章首加主讲版本与核实日期，章末加「本章出处」；13 章附录 JEP 编号与工具版本补官方链接；新增本更新日志；README 增加姊妹库、勘误入口与双许可说明；许可证改为文档 CC BY 4.0 + tools 脚本 MIT；新增 `tools/qa_check.py` 校验内链/锚点/合并版同步。

## 2026-12-08 · 全库 review 修正

- JEP 编号纠正、jcmd 命令纠错、状态表脚本（`tools/refresh_readme_status.py`）。
- 附录复核：JDK 27（2026-09-15 GA）、Arthas 4.3.6、async-profiler 4.6 条目更新；未重新核实条目保留「未核实」标注。

## 2026-08 · 初始版本

- Java 生产问题排查手册首版：00–13 章（快速索引、方法论与工具箱、内存区域、OOM、泄漏、GC 基础与调优、CPU、线程与锁、类加载与元空间、堆外与容器、生产案例、参数速查、附录）。
- 版本事实初次采集 2026-08-25。
