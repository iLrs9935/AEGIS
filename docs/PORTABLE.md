# AEGIS v3.0.2 — Windows x64 portable edition

## English

1. Extract the complete ZIP into a writable folder.
2. Run **AEGIS Command Terminal.exe**. Keep the executable and `_internal` together.
3. Choose **EN / 中文** at the top right to switch the interface language.
4. Open one of the five included workflows. The first three examples only process text and data.

Python is included. This package does not require a separate Python installation.

“Hibernate (S4) and exit” runs its cancellable countdown in AEGIS, then exits before a hidden Windows PowerShell helper requests hibernation. If the helper cannot start, AEGIS stays open. Later power-command results are recorded in `logs/power-helper.log` (or `%TEMP%/AEGIS/logs` if the application directory is not writable).

For Bark or other private values, copy `config.local.example.json` to `config.local.json` beside the executable and fill it in locally, or set the corresponding environment variables. Personal configuration and private workflows are not supplied.

The portable edition includes the standard workflow editor, vision/keyboard/mouse features and OK-WW nodes. Optional llama-cpp-python, GGUF models, CUDA libraries and DXCAM are not bundled. Use a source build with the required optional dependencies for those backends. OK-WW itself is a separate application.

The Windows executable is not code-signed. AEGIS source uses the MIT license; bundled dependencies retain their own licenses, including GPL-licensed PyQt6. Read `THIRD_PARTY_NOTICES.txt` and `THIRD_PARTY_LICENSES` for the component notices and source-distribution links.

Project, source and issues: https://github.com/iLrs9935/AEGIS

## 中文

1. 将整个 ZIP 解压到可写目录。
2. 运行 **AEGIS Command Terminal.exe**，让 EXE 和 `_internal` 保持在同一目录。
3. 用右上角 **EN / 中文** 切换界面语言。
4. 打开附带的五个示例工作流；前三个示例只处理文本和数据。

安装包已包含 Python 运行时，无需单独安装 Python。

“S4休眠并退出终端”先在 AEGIS 内完成可取消的倒计时，再退出软件，由隐藏的 Windows PowerShell 进程执行休眠。如果辅助进程启动失败，会保留终端；退出后的休眠命令结果记录在 `logs/power-helper.log`，软件目录不可写时记录在 `%TEMP%/AEGIS/logs`。

Bark 等私人参数可通过 EXE 同目录的 `config.local.json` 或环境变量提供。可先复制 `config.local.example.json` 再填写；发布包不包含作者的私人配置和工作流。

免安装版包含标准工作流编辑器、视觉/键鼠功能与 OK-WW 节点，不附带可选的 llama-cpp-python、GGUF 模型、CUDA 库或 DXCAM。需要这些后端时，请安装相应可选依赖并从源码构建。OK-WW 本体需要单独安装。

Windows EXE 未做代码签名。AEGIS 源码采用 MIT，附带依赖各自保留原许可证，包括采用 GPL 的 PyQt6；依赖声明、许可证和源码分发链接见 `THIRD_PARTY_NOTICES.txt` 与 `THIRD_PARTY_LICENSES`。

项目、源码与问题反馈：https://github.com/iLrs9935/AEGIS

## Execution review / 执行审查

Workflows run directly without an interactive approval, including imported/AI workflows, --autorun and nested workflows. --safe-power remains an explicit read-only mode; invalid nodes/edges and runtime configuration changes are still rejected.

正常运行不弹人工审批：本地、导入和 AI 图纸、--autorun 及图纸跳转均直接执行。--safe-power 仍为主动选择的只读模式；未知节点、无效连线和执行中配置变化仍被拦截。

Independent package verification / 独立验证实际 EXE：

```powershell
python scripts/verify_packaged.py --executable "release/my-build/dist/AEGIS Command Terminal/AEGIS Command Terminal.exe" --report release/package-evidence.json
```

This runs a disposable copy of the actual EXE: three built-in text/data workflows and an unapproved-system-node rejection. It does not validate real Bark, OK-WW, input or hibernation. The report records the executable SHA256. Startup validation in both languages is separate (`scripts/verify_packaged_startup.ps1`).
