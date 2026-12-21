
[⬅️ 上一章](15-disk-io-fd.md) · [📖 返回目录](README.md)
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

[⬅️ 上一章](15-disk-io-fd.md) · [📖 返回目录](README.md)
