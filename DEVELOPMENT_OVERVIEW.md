# Operation Painter 开发总览

## 0.9.12 历史冻结范围

人工验收覆盖 35 架飞机。baseline/accepted.json 固定游戏构建、加载顺序、各模块原始版本、逐文件 SHA-256、路由正反例统计及 ZIP 摘要。manual_acceptance 表示项目方在封装后反馈的实机结果。baseline/regression.json 保存开发时的状态回归和最终批次统计。两类证据须分开看。1.0.0 仍处于发行准备期，未重标 Lua 版本。

维护时从 [机型目录](AIRCRAFT_CATALOG.md) 找英文机型和来源 ID，再在 OperationPainter/config/models.json 按 model 找 plane_id、actor、body、roles、protected 和 profiles。OperationPainter_selection.json 留存人工选型和优先级，OperationPainter_catalog.json 保存已核实的分配结果。models.json 是生产输入。I 是原版，II 是 Sotoa，III 是 Special 或两个赛季机的 I3。Shadows 优先占用 IV，发生冲突时精选皮肤顺延至 V。禁止把同一来源重复计数。Su-33 的 Shadows 沿用原型成果。

## 如何从原版数据追踪一个槽位

以 PP0030_su33 的 IV 为例。其 donor 为 004。先查 evidence/all_slots.csv 的目录、公开 ID、材质对象、色图与 MRX，再用 labels.json 检查正式名称。目录编号、涂装 ID、菜单序号和角色阶段码是四个不同字段。不要把 004 当作剧情行号。对 REX 的 012 行，游戏仍选用原来的 012，构建时准备它对应的 IV 变体，原版 012 仍是 I 的还原来源。其他阶段和僚机分别走自己的行。Kate 的 051 没有变体。

phase2/reader.py 从本地 Studio 设置取得原版容器位置和读取配置。旧 TOC 摘要保留作审计，0.9.13 起按实际目录边界和所读数据块校验，按块范围、对齐、实际大小、解压结果及摘要校验，读取器不再依赖历史小样本大小。zen.py 解析名称和导出，namehash.py 负责包名和对象的标识运算。parse.py 处理未版本化属性、资产引用、材质参数及序列化跨度。phase2/source.csv 是历史核验过的包摘要子集。精简索引不包含纹理、解密材料或完整原版资源。

OperationPainter/tools 下的 actors 从已登记蓝图候选与原版僚机表验证唯一类、导出类型和机体依赖。index 核对原版表、UI 映射、剧情行、保护和 donor。check 输出每架机的 OperationPainter_index.json，其中 plan 是执行计划，materials 记录有效纹理与所属层，source_sha256 用于定位依赖变化。与正式基准不同的结果须人工复核。

## 生产与回读

1. inheritance.inspect 解析有效父链，识别定义参数的实际节点。variant 为需要变更的节点生成独立资源，保留未变更的原生依赖。原版共享父节点不会被覆盖。assets.rewrite_imports 核对对象导入及依赖，未识别的字段不能用字符串替换兜底。
2. lrip.graphs 逐行核对原版、变体、贴花和父链。check_routes 在 Lua 模拟环境测试正确父对象，以及错误对象名、错误目录、跨机型和可区分的跨槽位父对象。tests 中 layers 对遮罩和颜色来源执行反例测试。
3. runtime.emit 输出 profiles Lua 和原生编译所需的机型头。菜单 ID 与可路由剧情 ID 分开，后者是前者的严格子集。每架机单独编译选择器，不能用一份其他机型的 DLL 替换。Su-33 还保留旧偏好的只读兼容入口。
4. pack_graph 生成包存储头和数据块，调用 retoc，按对齐规则处理并回读。layout_group 将独立产物放入一个加载器子目录，检查重复标识及启用、禁用和默认扫描结果。统一入口读取已验收的文件顺序，不按字典排序重建。
5. build.py 为归档版的统一入口，替代历史按批次增量脚本。只接受本次冻结的 35 个机型。要验证未经修改的安装包，运行 verify.py，无需生成任何材质。重建命令严格对照原包，不能自动登记新基准。

## 诊断顺序

- 没有菜单时先查启动日志、Lua 5.4、目录层级以及容器是否完整。出现 MIC_ERROR 或 MENU_BLOCKED 时检查目标路径和父节点。不要跳过父级校验。查表成功与刷新成功是两个不同结果，后者还要求正确的原生回调绑定及父级回读。
- 选择保存正常但切机丢失时，先对照 Aircraft 下的模型键，再区分原生普通选择和其他机型的网格。旧逻辑曾把外机型焦点当成切回原版的理由。现在外机型只暂停路由，自身普通涂装仍优先。tests/operation_painter_return.lua 和 state.py 覆盖返回展示机和多进程恢复。
- 每个模块保留用户选择、当前资格与实例状态三个层次。切世界时清理观测缓存和绑定，不能跨世界复用旧对象。具体加载顺序和原生回调见 [架构](ARCHITECTURE.md)。
- 用户本地应用数据目录下的 OperationPainter_selection.ini 保存在 OperationPainter 文件夹中。Aircraft 节以机型为键，值为罗马数字。Logging 节 Diagnostic=1 开启按需诊断。OperationPainter_runtime.log 单文件上限 256 KiB，另留三份历史，默认抑制重复消息。

## 已停止的路线

早期热键与 MID 换纹理试验确认了剧情贴花可以继续工作，但重新加载机库后出现镜面和色块异常。同步 MRX 和释放纹理持有均未可靠消除异常，不能据此断言虚拟纹理池故障。新增原生卡片曾在选择时崩溃。0.8.0 的多播委托 Add 路径有重复崩溃记录。早期直接读写剧情软引用也发生过任务加载崩溃。最终版本采用受限路由、独立 MIC 和原生完成回调，保留二级菜单。历史实现和原始转储留在旧工程。

## 0.9.13 历史更新复核

本机 Steam 构建 27079173 的 35 份生产索引与 26581806 存档相同。共核对 1083 个去重导出包摘要，另核对 105 个角色蓝图的归属、导出及依赖。93 对容器与旧包逐文件相同。1408 个剧情行与槽位组合通过模拟。当时的核验记录保留在 `baseline/candidate_0.9.13.json`。详见构建指南和架构中的更新章节。

## 0.9.14 双机 Special 涂装更新

Su-30SM -MHY- 和 ADFX-02 -PIX- 均在 III 使用原版 Special，I3 从 III 移到 IV。其余机型及运行时仍使用 0.9.13 的相同文件。维护者确认实机验收通过；发布包与已验收 ZIP 字节相同。见 [开发与验证归档](docs/DEVELOPMENT-v0.9.14.md)。
