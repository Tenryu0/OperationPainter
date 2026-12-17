# 运行时与材质架构

## 原生决定角色和阶段

从 DA_LiveUIInformationSettings 的 NarrativeSkinSettings 解析 DA_NarrativeSkinDataAsset，按 PilotNarrativeSkinMappings 取阶段码。DT_Skin 和 CDT_Skin 提供 ID、类型、所属机型与 DecalMaterialRef。evidence 中的 missions.csv、selector.csv 和 fields.csv 是原生调用链的调查记录。任务号不作为运行时角色开关。

|角色|剧情材质号|策略|
|---|---|---|
|REX|012 / 013 / 014 / 015|沿用游戏阶段|
|Baxter|021 / 025|独立分流|
|Tasha|031 / 035|独立分流|
|Coster|041 / 045|独立分流|
|Kate|051 / 055|051 保持原样，055 可路由|

每架机有 11 个可替换剧情行。I 指向原版。II 起每个槽位建立一组独立 MIC（Material Instance Constant）。从剧情子材质出发，沿父链寻找有效参数的定义方。按来源涂装调整 Basecolor 与 Livemap，核对 Normalmap 不变。继承参数涉及父节点时只克隆必要节点并改写克隆间的导入引用。保留剧情行原有的编号、贴花、标量及向量，已审核的分层颜色例外见已知限制。所有新增资源位于 /Game/OperationPainter 下，原生贴图仍由游戏提供。每个机型每套新增槽位一对 IoStore 文件。

## 启动与路由

entry.lua 是验收 ZIP 顶层入口的原件。它按固定顺序执行各机型目录的 main.lua。每个模块从自身目录加载 profiles、policy、engine、menu、preferences、route、session、log，以及本机型编译的 Paths 与 Selector DLL。profiles 来自构建器，包含机体、类路径、受保护清单、剧情行和每槽位目标。五槽版本由 runtime_scripts 在封装时对菜单与偏好模板作受断言约束的展开。

policy 与 engine 限制世界、机体、玩家、展示机和僚机身份。route 解析 MIC 并验证完整对象、父材质和纹理。Su-33 单父校验保留 tools 中已实际使用的 096 模板，其余模块按行及槽位校验父路径。加载失败不能继续对未校验目标换色。Paths 桥在受限表项上操作，Selector 使用生成的菜单和剧情 ID 白名单。禁止按任意路径写入，必须先通过实际布局校验。

session 将用户偏好、当前原生选择资格、世界令牌和即时实例分开管理。初始化、BeginPlay、EndPlay、控件与 MID 创建通知配合游戏线程轮询工作。进入新世界时撤销旧路由，清理实例观察和菜单引用。普通预览、任务强制指定和退出战役时恢复原生引用。机型切换保留各自偏好，普通皮肤拥有优先权。

对即将加载的对象，route 在原生加载前切换剧情行引用。对已存在或异步完成的展示机，重新核验所属对象、当前实例、行号、两侧贴花及绑定关系，再向原生 OnCompleteLoadDecal 提供所选 MIC，最后核对新 BaseDecalMID 的 Outer 及父路径。预览后撤销临时表路由。游戏创建 MID 并分配部件。运行时没有通过持续写 MID 纹理参数来换色。

## 0.9.13 原生桥的兼容性判定

两个 DLL 在首次查询时调用 operation_painter_compat.h 中的只读检查，按 DLL 缓存结果。优先验证已知位置，移动后仅在匹配权限和边界的 PE 节内寻找相同的布局证据。程序映像大小用于界限检查。没有通过候选地址调用游戏函数。七组证据涵盖 SkinDataMap_、LiveSkinDataTable 大小及关键字段、OnCompleteLoadDecal 的参数顺序与类型、菜单行索引及步长、完成回调取值、编辑模型键与哈希链、信息管理器到行内软路径的查找关系。

每次访问仍校验 Lua 参数形状、对象与数组范围、原生 Find 结果、行地址与键、当前名字对和弱缓存状态。失败时拒绝相应操作。各机型模块独立验证 MIC 与父对象，缺少必要材质时不授权该机型切换。菜单仍须有已登记机型行作证据。新普通行仅在与已核对的同一 ID 分段一致时允许共存。未知分段混合时暂停该列表，禁止为新行写入剧情材料。
