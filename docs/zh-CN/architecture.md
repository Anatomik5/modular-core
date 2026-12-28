[Русский](../architecture.md) · [English](../en/architecture.md) · [Deutsch](../de/architecture.md) · **简体中文**

[概览](README.md)  ·  [开发计划](roadmap.md)  ·  **架构**  ·  [模块](modules.md)  ·  [评测](benchmarks.md)  ·  [参与贡献](contributing.md)

> [!NOTE]
> 本页由 AI 辅助从俄语翻译，可能存在偏差。如有疑问，请以[俄文原版](../architecture.md)为准。

# 架构与本地推理

```mermaid
flowchart LR
    Q["问题"] --> T["内置运算"]
    T --> V["校验"]
    Q --> E["已注册函数"]
    E --> B["结果总线"]
    V --> B
    Q --> C["组装上下文"]
    B --> C
    C --> W["回答模型"]
    W --> A["文本回答"]
```

## 请求流程

1. [应用程序](../../modular_core/pipeline.py)接受单行输入，最多 200 个 UTF-8 字节。过滤器会阻止部分涉及隐私的标记和保留分隔符，但无法保证匿名化。
2. 内置的 `tools` 模块选择运算。规则不足时，已配置的规划模型可以提出表达式或操作标签。程序检查建议是否对应当前问题、操作数是否正确以及运算是否允许，随后接受、重新计算或丢弃结果。
3. 数据总线按注册顺序依次调用函数。各函数自行判断是否有相关数据。某个函数出错时，其他函数仍可运行。同一键出现不同值时，所有冲突记录都会被排除。空间不足时优先保留较早注册的来源。
4. 问题、JSON 记录和指令总计最多 1100 字节。只有实际传递 `tools` 记录时，计算指令才会占用空间。若没有记录，模型只收到原始问题。
5. `inspect().prompt` 显示回答模型的输入。`packet.records` 和 `packet.skipped` 分别显示已传递和已跳过的记录。即使原始数据正确，模型仍可能转述错误。目前尚未校验最终文本。

## 内存与模型切换

![同时只运行一个服务](slot.svg)

每次请求都会创建独立的内存总线。如需持久化，应用可以另建使用 `SQLiteStore` 的 `MemoryBus`，并按数据域授予端口读写权限。更换模型不会清空存储。应用需要自行管理对话记录和记忆检索。SQLite 以明文保存数据。

## 在 Windows 上运行 GGUF

将[示例配置](../../examples/models.example.toml)复制到仓库根目录并命名为 `models.local.toml`。以配置文件为基准，填写可信的 `llama-server.exe` 和 GGUF 文件路径。前两条命令需要 `server` 和 `models.writer`，第三条还需要 `models.planner`。

```powershell
python -m modular_core "What is 17 * 23?" --models models.local.toml
python -m modular_core "What is 17 * 23?" --models models.local.toml --plain
python -m modular_core "A box held 46 cards. We removed 13. How many are left?" --models models.local.toml --planner planner
```

第一条命令使用模块，第二条直接发送问题，第三条允许调用规划模型。可用 `--writer` 选择其他回答模型。每次命令行调用都会新建模型池。

**资源限制。** 每个 Python 解释器同时运行一个服务。Windows 作业对象将服务和启动进程的 CPU 总用量限制在 50% 以内，合计已提交内存限制为 512 MiB。GPU 已禁用。内存映射的权重和主程序还会占用额外的物理内存。

[适配器](../../modular_core/runtime/gguf.py)使用 `127.0.0.1`、随机端口和临时凭据。服务需要支持 `--offline`、`--device none`、`--reasoning off` 和 `--no-webui` 等参数。每个模型使用一个 GGUF 文件。上下文长度为 512 个词元。符合字节限制的文本在分词后仍可能超出上下文。

## 项目结构

| 路径 | 用途 |
|---|---|
| `modular_core/core/` | 总线、记忆、缓存和结果格式 |
| `modular_core/experts/` | 计算、日历、库存查询和手指动力学 |
| `modular_core/routing/` | 运算选择与校验 |
| `modular_core/pipeline.py` | 应用组合与上下文组装 |
| `modular_core/runtime/` | GGUF 加载及 Windows 资源限制 |
| `examples/` | 传感器示例及配置模板 |
| `tests/` | 无需模型权重的离线测试 |
| `benchmarks/` | 历史模型对比 |
