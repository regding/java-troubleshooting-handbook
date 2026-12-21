# Java 生产问题排查手册

[![License: CC BY 4.0 + MIT](https://img.shields.io/badge/License-CC%20BY%204.0%20%2B%20MIT-blue.svg)](LICENSE)
[![JDK](https://img.shields.io/badge/JDK-8%2F11%2F17%2F21%2F25-brightgreen)](https://openjdk.org/)
[![Platform](https://img.shields.io/badge/Platform-Linux%20%7C%20macOS%20%7C%20Windows-lightgrey)]()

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

## 贡献指南

欢迎提交 Issue 和 Pull Request！

1. Fork 本仓库
2. 创建特性分支：`git checkout -b feature/your-feature`
3. 提交改动：`git commit -m "feat: 描述你的改动"`
4. 推送分支：`git push origin feature/your-feature`
5. 创建 Pull Request

**内容规范**：
- 每章保持统一结构：📌30秒速览 → 背景原理 → 症状识别 → 定位手段 → 解决方案 → 常见误区 → 考点速查表
- Mermaid 图中的中文节点/子图名必须加双引号
- 案例需注明出处（公开技术社区博客/官方文档）；综合案例须标注「综合」且数字标示意
- 版本号以 OpenJDK JEP 页面与 GitHub Releases API 为准
- 勘误规范：事实错误请附章节与行号、原文、正确说法及出处链接（官方文档/JEP/release 页优先）；命令类问题请附 JDK 版本与实际输出。无出处的「我记得」不作为改稿依据。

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
