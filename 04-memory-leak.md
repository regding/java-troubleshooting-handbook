
[⬅️ 上一章](03-oom-scenarios.md) · [📖 返回目录](README.md) · [➡️ 下一章](05-gc-fundamentals.md)
# 04 · 内存泄漏：判定、定位与经典模式

> 主讲版本：JDK 8/11/17/21/25（差异处注明，JDK 27 默认变化见 [13 章附录](13-appendix-references.md)）；核实日期：2026-12-21

> **📌 30 秒速览**
> 1. Java 有 GC 也有泄漏——泄漏的本质是「**仍然可达但不再使用**」的对象：GC 够得着（不是垃圾），业务用不上（白占内存）。
> 2. 判定标准不是「内存高」，而是 **FGC 后老年代不回落 + 多次 dump 对比持续单调上涨**。缓存类应用要区分「缓存增长」与「真泄漏」。
> 3. 定位黄金组合：MAT Leak Suspects 找嫌疑 → Dominator Tree 看 retained 排序 → Path to GC Roots (exclude weak/soft) 看引用链 → 落到具体代码字段。
> 4. 高频泄漏源 Top4：无界容器、ThreadLocal、监听器/回调未注销、ClassLoader 类元数据。

---

### 4.1 泄漏 vs 正常缓存 vs 容量不足

| 维度 | 内存泄漏 | 正常缓存膨胀 | 容量不足 |
|------|---------|-------------|---------|
| FGC 后老年代 | 不回落，阶梯上升 | 回落明显，随后再涨 | 能回落到较低水位 |
| dump 特征 | 少数对象支配巨量内存 | 缓存条目数≈业务键数量，合理分布 | 无异常大户，普遍偏多 |
| 增长曲线 | 单调递增，与流量无关 | 与业务量正相关后趋平 | 流量涨才出现 |
| 重启后 | 一段时间后复发 | 复发速度与流量相关 | 高负载即触发 |

**判定实验**：对疑似泄漏实例做「静置观察」——摘掉流量后老年代占用应逐步回落（缓存过期）或维持不变；如果连 Full GC 都拉不下来，基本实锤泄漏（活引用还在）。

---

### 4.2 泄漏定位标准流程

```mermaid
flowchart TD
    S["怀疑泄漏:FGC后O列不落"] --> A["取dump#1<br/>jcmd GC.heap_dump"]
    A --> B["间隔24h或一个业务周期<br/>取dump#2"]
    B --> C["MAT Histogram对比<br/>按retained排序找增长最快类"]
    C --> D["Dominator Tree确认<br/>谁支配了这些对象"]
    D --> E["Path to GC Roots<br/>exclude weak/soft/phantom"]
    E --> F{"引用链头是什么"}
    F -->|"静态集合/Map"| G1["无界容器模式→§4.3"]
    F -->|"ThreadLocal"| G2["线程复用脏entry→§4.3"]
    F -->|"Listener/Callback"| G3["注册未注销→§4.3"]
    F -->|"ClassLoader"| G4["类元数据泄漏→09章"]
    F -->|"第三方库内部"| G5["查已知bug+版本升级"]
```

操作细节：
- ⚠️ **dump 前置警告**：`GC.heap_dump` 默认先触发 Full GC（大堆停顿可达分钟级），文件已存在会失败（需 `-overwrite`/`-gz`），先确认磁盘/持久卷空间（容器 tmpfs 重启即失），dump 含敏感数据走合规传输；不想触发 FGC 用 `-all`（含垃圾对象、对比噪声大）。下面流程每一步取 dump 都适用此警告；
- dump 间隔选择：覆盖至少一个完整的业务周期（天级任务选 25h）；live dump 本身先 FGC、取到的已是回收后状态，不要再额外手动触发 FGC 叠加停顿；
- MAT 对比：Histogram 视图顶部下拉切换到第二个 dump → 右键 List objects 或直接看 `+/-` 增量列；
- 引用链判读：从可疑对象往上读，直到 GC Roots（线程栈局部变量 / 静态字段 / JNI 引用），**链上最后一个业务类字段就是修复点**。

---

### 4.3 经典泄漏模式（十类，非排名）

| # | 模式 | 典型代码特征 | 修复 |
|---|------|-------------|------|
| 1 | 无界静态集合当缓存 | `static Map<K,V> cache = new HashMap<>()` 只 put 不删 | Caffeine：maximumSize + expireAfterWrite |
| 2 | ThreadLocal 忘 remove | 线程池线程复用，value 常驻 | try-finally 里 remove；或阿里 TransmittableThreadLocal 规范用法 |
| 3 | 监听器/回调只注册不注销 | `addListener(this)` 无对应 remove | 生命周期对称管理（@PreDestroy 注销）|
| 4 | ClassLoader 泄漏 | 热部署/Groovy 动态生成新 loader | 复用 loader、显式 close（见 09 章） |
| 5 | 连接池/流未关闭 | 异常路径跳过 close | try-with-resources 全覆盖 |
| 6 | 自定义 equals/hashCode 缺失 | 对象放入 Map 后无法 get/remove（永远 miss） | 补齐两方法或改用不可变键 |
| 7 | 可变对象作 key 后被修改 | hashCode 变化导致 entry 成孤儿 | key 用不可变对象 |
| 8 | 子系统持有外部大对象 | Session/Context 里塞全量数据 | 只存标识，数据外置 Redis |
| 9 | 非堆内 native 资源 | DirectBuffer/JNI/ZipFile 未释放 | 显式 release/close（见 10 章） |
| 10 | 过期引用堆积 | 数组池化后不清尾元素（object pool） | 归还时清空槽位引用 |

**ThreadLocal 专项原理**：每个 Thread 内有 ThreadLocalMap，Entry 的 key 是 WeakReference 指向 ThreadLocal 对象，**value 是强引用**。GC 后 key 可能变 null 但 value 还挂着（stale entry）——线程不死则 value 永不回收。这就是「线程池 + ThreadLocal + 大对象 = 泄漏三兄弟」的机制根源：

```mermaid
flowchart LR
    T["Thread(线程池,长命)"] --> M["ThreadLocalMap"]
    M --> E["Entry"]
    E -.WeakReference.-> K["ThreadLocal对象<br/>可能被GC=null"]
    E -->|"强引用!"| V["Value大对象<br/>无法回收"]
    style V fill:#f96
```

---

### 4.4 MAT 实操速成

```bash
# ⚠️ 服务端抓 dump:默认先 FGC(大堆慎用),先 df -h 确认持久卷空间,文件已存在会失败
jcmd $PID GC.heap_dump /data/dump/app-$(date +%m%d).hprof
# 下载到分析机(MAT 侧 -Xmx ≥ dump×1.5,经验值);含敏感数据走合规通道
scp ... ; # 或走对象存储中转
```

**先分清四个概念**：**浅堆（shallow size）**是对象自身占的字节（对象头+字段，不含引用对象）；**深堆（retained size）**是回收该对象能连带释放的总量，即只经它可达的全部下游之和；**支配（dominance）**指 X 位于 GC Roots 到 Y 的每条可达路径上，删 X 则 Y 必被回收；**支配树**把每个对象挂到其最近支配者下，节点 retained size 即其子树深堆——泄漏分析以 retained 排序为准，浅堆最大者往往不是真凶。

MAT 四个视图的任务分工：

| 视图 | 回答的问题 | 用法要点 |
|------|-----------|---------|
| Overview → Leak Suspects | 「最可疑的泄漏点是哪？」 | 自动报告，先看 Problem Suspect 1/2 |
| Histogram | 「哪类对象最多/最大？」 | 按 Retained Heap 排序；右键 Merge Shortest Paths to GC Roots |
| Dominator Tree | 「谁占着内存不放？」 | 按 Retained 排序；展开树看它支配什么 |
| OQL | 「精确捞某类对象」 | `SELECT s FROM java.lang.String s WHERE s.@retainedHeapSize > 1048576` |

**Path to GC Roots 的选项语义**：`exclude weak/soft references` 是默认推荐——弱软引用随时可回收，不算泄漏根；勾上 include 反而会误导。若链头是 `Finalizer` 相关，转查 finalize 重载与 F-Queue 积压（优先 `jcmd $PID GC.finalizer_info`，旧式 `jmap -finalizerinfo $PID`）。

**两个 dump 对比实操**：MAT 主界面 → Open Heap Dump 选 dump#1 → Histogram → 顶部工具栏「Compare to another Heap Dump」选 dump#2 → 结果按 Objects 增量排序列出增长最快类。

---

### 4.5 运行时轻量排查手段（拿不到 dump 时）

```bash
# 直方图采样:每10分钟记一次Top20,观察哪些类单调增长
# ⚠️ 不要无限循环裸跑:设采样次数上限+日志轮转+进程存活检查,避免写爆磁盘/进程已重启还在采旧 PID
for i in $(seq 1 72); do kill -0 $PID 2>/dev/null || break; jmap -histo $PID | head -23 >> histo.log; sleep 600; done
# 分析:awk统计同名类的实例数随时间的变化趋势

# Arthas 在线查静态集合大小
sc -d com.app.CacheHolder          # 确认类来自哪个jar
vmtool --action getInstances --className com.app.CacheHolder --limit 5 \
       --express 'instances[0].cache.size()'   # Map 取条目数是 size() 方法;cache.size 会按 key 查找取不到(Caffeine 用 estimatedSize())
```

JFR 辅助：开启 OldObjectSample 事件（profile 档默认开）记录「长寿对象」的分配栈，直接回答「这批 8 小时没被回收的对象是在哪里创建的」——JMC 里 Old Object 视图按存活时长排序，比 dump 更早发现泄漏苗头。

---

### 4.6 常见误区

| 误区 | 正确认知 |
|------|---------|
| 内存高就是泄漏 | 先做 FGC 回落实验 + 曲线形态判断，缓存/容量问题很常见 |
| 用 jmap -histo:live 当监控 | 每次 live 都触发 Full GC，高频执行会自己制造 GC 风暴 |
| WeakHashMap 万无一失 | value 强引用 key 时形成环，照样泄漏；且无淘汰策略语义 |
| dump 分析只看最大对象 | 要看 retained（支配树），浅堆最大的往往不是真凶 |
| 泄漏一定在业务代码 | 第三方库 bug（连接池/序列化缓存）占比不低，结合版本 changelog 查 |
| 软引用缓存很安全 | 内存压力下才回收，堆没到阈值前一样无限堆积拖慢 GC |

---

## 面试题精选（含追问）

> 本节只给答题骨架，细节见正文对应节。

- **Q1 有 GC 为何还泄漏？** 泄漏对象「可达但无用」，强引用链不断 GC 不回收（§4.1、§4.3）。追问：GC Roots 可达者永不回收；intern 字符串是 StringTable 弱引用、无强引用可 GC，不跟随 ClassLoader。
- **Q2 不重启怎么判断泄漏？** FGC 后老年代不回落、直方图 Top 类单调涨、Arthas 读嫌疑缓存 size，三者互证（§4.2、§4.5）。追问 dump 太大：服务端 MAT headless 只下报告、JFR OldObjectSample、gzip 分块（hprof 压缩比约 3~5 倍）。
- **Q3 ThreadLocal 为何泄漏？** Entry key 弱引用、value 强引用，线程池长命则 stale value 堆积，finally 里 remove（§4.3）。追问：InheritableThreadLocal 只在建线程时拷贝，池复用会拿到残留值，上下文传递用 TTL 并 wrap。
- **Q4 浅堆 vs 深堆？** retained=回收它能连带释放总量，泄漏以 retained 为准；支配=X 在 Y 的所有可达路径上（§4.4）。
- **Q5 Caffeine 为何防缓存泄漏、坑在哪？** 容量上限+W-TinyLFU+过期把风险收敛为配置；坑在 weigher 恒 0、loading 击穿、监控条目数（§4.3）。追问：weakKeys 改用身份相等，语义大变，多数场景用 expireAfter。
- **Q6 怀疑第三方 SDK 泄漏怎么举证？** dump 引用链链头在 SDK 包内→查其 issue/changelog→最小复现 demo→升级/替换后曲线恢复，四步带证据推动。

---
## 考点速查表

| 考点 | 一句话要点 |
|------|-----------|
| 泄漏本质 | 可达但不可用：GC 够得着、业务用不上 |
| 判定标准 | FGC 后 O 不落 + 双 dump 对比单调涨，二者同时成立才算 |
| 定位链路 | Leak Suspects→Dominator Tree→Path to GC Roots(exclude weak/soft) |
| Top 模式 | 无界容器/ThreadLocal/监听器/ClassLoader/流未关/坏 hashCode |
| ThreadLocal 机制 | key 弱 value 强，stale entry 随线程长命堆积，finally remove |
| MAT 对比法 | Histogram Compare to Heap Dump，增量排序锁定增长类 |
| 轻量替代 | histo 定时采样 + Arthas vmtool 读缓存 size + JFR OldObjectSample |
| Caffeine 防漏 | 上限+过期+淘汰把风险变配置问题；weigher=0 是隐形坑 |
| 举证第三方 | 引用链截图+issue 检索+最小复现+替换验证四步闭环 |


## 本章出处

- [Eclipse MAT 官方文档](https://eclipse.dev/mat/)
- Oracle《Java Platform, Standard Edition Tools Reference》与《HotSpot Virtual Machine Garbage Collection Tuning Guide》（docs.oracle.com）
- 本章阈值/量级数字（如有）为生产经验量级，非官方默认值，适用条件见正文；官方默认值以对应版本文档为准。

---

[⬅️ 上一章](03-oom-scenarios.md) · [📖 返回目录](README.md) · [➡️ 下一章](05-gc-fundamentals.md)
