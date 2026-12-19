# 构建与验证

在独立仓库根目录运行。建议 Windows x64、CPython 3.13 x64、Lupa 2.8（Lua 5.4）。不得使用 -O 或 PYTHONOPTIMIZE。所有命令均不启动游戏，不执行安装。源码与验收 ZIP 分离。

## 只验证验收 ZIP

从维护者取得与 baseline/candidate.json 匹配的单一 ZIP，放入根目录 dist，保留文件名。只对可信仓库和可信安装包运行，状态测试会在隔离的临时工作目录中加载包内项目 DLL。

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -B OperationPainter/verify.py
```

脚本先核对 SHA-256、成员大小写唯一性、CRC、逐文件摘要、入口和运行时模板，再使用 Lua 模拟展示机返回，并在六个独立进程的临时用户数据目录中验证机型选择。通过标准为 PASS 35 95 130 和 state passes=6。该测试不验证实际画面。

## 原版索引与构建环境

安装有使用权的游戏 PC 版本。本次核对构建为 27079173。通过原作者发布渠道取得 ACE8 Skin Studio（Nexus Mods 编号 52），在本机完成只读资源配置。不要把 Studio 配置复制进仓库。取用自身获授权环境的 Oodle 解压库。安装 Visual Studio Build Tools 的 MSVC x64 C17 和 Windows SDK 10，使用标准安装位置，保留 Windows PowerShell。自 retoc 上游获取与 tools 中 RET_HASH 相符的 Windows 构建。准备已验收的飞控便携包 2.5.4.1 与 IoStoreLoaderMod 1.3.1 源码及组件用于独立扫描验证。

复制 local.example.json 为未跟踪的 local.json。填写四个绝对路径，推荐 JSON 中使用正斜杠。不得在模板中填写实际路径或密钥。

|键|指向|
|---|---|
|studio_settings|Studio 的 settings.json，需能定位 paksDir 且已有有效读取配置|
|oodle|获授权的 oo2core_9_win64.dll|
|retoc|retoc.exe，SHA-256 为 a145f3557ec60b163ed1b78b2f380232d2753fa30350c8013c98e171db3ae7e7|
|portable|含 Feature-Settings.ps1 与 ue4ss-mods 的便携版根目录，保留加载器 source/src 及 dlls|

也支持通过 OP_PATHS 环境变量传入相同的路径 JSON，优先于 local.json。该变量仅包含位置。

```powershell
.venv/Scripts/python.exe -B OperationPainter/build.py check
.venv/Scripts/python.exe -B OperationPainter/build.py layout
```

check 读取本机资源，核对 35 份角色、蓝图、涂装和保护配置，写入 build 下各机型的审计索引。layout 需要 dist 中验收 ZIP，编译经哈希锁定的加载器目录扫描片段，在临时目录校验默认 95、禁用 0、启用 95 及每对容器的 retoc 完整性。不会在游戏中挂载。

## 仅供后续复现

```powershell
.venv/Scripts/python.exe -B OperationPainter/build.py reproduce
```

此操作从原版生成变体、编译项目自身 DLL、检查路由和依赖、统一封装至 build。无需旧开发目录或历史 ZIP。只有全部成员及 ZIP 摘要都匹配才会写出重建包，随后必须等目录校验完成。编译器、SDK、压缩库版本差异也可能造成摘要不同。遇到差异保留基准并检查详细输出，不把重建结果覆盖到 dist。归档期间按要求未重新生成已验收材质，未执行此全量命令。执行过 check、layout、verify 及原有成员的内存重封装比对。

不要提交 build、dist、local.json、Studio 设置、工具二进制、原版资产或日志。运行时更改需重新进行机库、往返切机、静态预览、出击、任务重启、角色阶段、051 保护、恢复原版及完全重启后的实机验收。

## 游戏更新后优先复核

运行 `python -B OperationPainter/update.py`。需要完整本地配置和 dist 中 baseline/accepted.json 锁定的 0.9.12 原包。此入口核验实际程序文件、原版索引和已封装 MIC，读取每个旧容器并逐项检查导入、父链、纹理和剧情行。未调用 MIC 生成器。容器存在差异时应先复核对应机型，不自动重建或登记验收。通过后输出 0.9.13 测试包和 candidate.json。仅在需要重新构建测试包时运行。普通用户更新游戏无需调用生产脚本。

verify.py、build.py layout 和 reproduce 以当前的 `baseline/candidate.json` 为目标。`baseline/accepted.json` 保留 0.9.12 的历史人工基准，`baseline/candidate_0.9.13.json` 保留 0.9.13 的回归对照。旧版完整工程见 Git 提交 e0cd99b。所有测试镜像均在内存内操作，不能用修改游戏程序的办法执行负例。脚本需要原版游戏文件读取权限，产物目录仍为 build 和 dist。


## 0.9.14 双机定向复现

从 0.9.13 对照输入复现时使用 `python -B OperationPainter/update_special_0914.py`。需要 `dist/` 中摘要匹配的 0.9.13 ZIP 和已经配置的本机读取环境。应在独立工作副本复现，不运行脚本来准备或覆盖正式发行附件。

脚本只重建 Su-30SM -MHY- 和 ADFX-02 -PIX-，并要求其他 ZIP 成员与原生模块逐字节一致。可选的 `OP_PATHS.loader` 指向现有 IoStoreLoaderMod 的只读扫描器源码目录。脚本生成新的本地候选，不安装、不发布。v0.9.14 正式附件沿用维护者实测过的原 ZIP，没有重新构建。
