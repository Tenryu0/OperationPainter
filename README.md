# Operation Painter

ACE COMBAT 8 离线战役涂装 MOD。35 架机型共用一套菜单，保留原版 Narrative Skin，另有 93 套剧情涂装。游戏继续决定飞行员、剧情阶段和强制涂装。详见[完整机型表](AIRCRAFT_CATALOG.md)。

目前为 1.0.0 审核准备。冻结对象为已通过人工实机验收的 0.9.12，未发布 Release。源码仓库不带安装 ZIP。项目许可待权利人确定，暂未授予开源许可。

## 安装与使用

1. 退出游戏，停用旧测试包及重复的涂装容器。使用已配置的 UE4SS（Lua 5.4）及 IoStoreLoaderMod 1.3.1。仅用于离线战役，验收游戏构建为 26581806。
2. 使用单一归档 `OperationPainter_Batch4_0.9.12_Grouped.zip`。便携版 2.5.4.1 在附加 MOD 管理中按 UE4SS 模组结构导入，确认两个目录均已部署。手动安装则把 ZIP 根下的两个目录合并进当前 UE4SS 的 Mods 目录。保留现有加载器及其配置。
3. 检查 `Mods/OperationPainter/Scripts/main.lua` 和 `Mods/IoStoreLoaderMod/OperationPainter/` 下的 93 对 utoc、ucas。UE4SS 加载脚本和本项目原生组件，IoStoreLoaderMod 挂载独立材质。不要多套一层目录。仅启用已有加载器和 OperationPainter，不替换加载顺序文件。
4. 在战役机库选中原生 Narrative Skin 后，从下拉菜单选用对应槽位。选择 I 恢复原版。普通静态皮肤仍通过原生列表选择。每架飞机单独记忆偏好。
5. 卸载时退出游戏，移除本包的上述两个专属目录或在便携管理器中卸载本包。保留 IoStoreLoaderMod 本体。可选保留用户本地应用数据目录下的 OperationPainter 文件夹以便下次恢复偏好。

## 维护索引

[开发总览](DEVELOPMENT_OVERVIEW.md) · [架构](ARCHITECTURE.md) · [构建](BUILD_GUIDE.md) · [变更](CHANGELOG.md) · [限制](KNOWN_ISSUES.md) · [第三方说明](THIRD_PARTY_NOTICES.md)
