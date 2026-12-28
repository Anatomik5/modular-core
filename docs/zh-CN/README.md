[Русский](../../README.md) · [English](../en/README.md) · [Deutsch](../de/README.md) · **简体中文**

![Modular Core](cover.svg)

**概览**  ·  [开发计划](roadmap.md)  ·  [架构](architecture.md)  ·  [模块](modules.md)  ·  [评测](benchmarks.md)  ·  [参与贡献](contributing.md)

> [!NOTE]
> 本页由 AI 辅助从俄语翻译，可能存在偏差。如有疑问，请以[俄文原版](../../README.md)为准。

**把部分任务交给专用模型，普通笔记本电脑能否达到更大语言模型的回答水平？** Modular Core 是一个用 Python 编写的实验平台。一种方案让可插拔函数提供计算结果和观测数据，再由语言模型作答。另一种方案由路由器为每个问题选择一个本地模型。运行时依次加载各模型，以控制内存峰值。

> **0.4.0 结论 · 已暂停模型路由方向的研发。** 在最终测试的 32 道题中，Qwen3 8B 单独答对 18 道。增加准入筛选后仍为 18 道，取消筛选则降至 14 道。Qwen3 14B 单独答对 19 道。本次实验中，专用模型没有带来优势。

![四种方案在 32 道题上的答对数、耗时中位数与内存峰值](qualified.svg)

_耗时只统计预热后的请求，不包括加载和切换模型。14B 权重的量化压缩程度更高。所有模型均在 CPU 上运行。_

两个 Qwen2.5 7B 专用模型都未通过准入测试，因此筛选方案的 32 道题全部由 8B 作答。工作集峰值比 14B 低 17%，与单独使用 8B 完全相同。“22B”是磁盘上三个模型的标称参数量之和。每道题只由一个模型作答。

**哪些模块有帮助？** 在实验 03 中，计算工具和结果校验让 4B 在 32 道题中的答对数从 19 道增至 25 道。在实验 04 中，引入两个小语言模型的建议后，4B 在 48 道题中的答对数从 23 道降至 19 道。两次实验使用不同的题目。[五次实验与 V40 存档](benchmarks.md) · [核心架构](architecture.md)

## 无需模型权重即可核对结果

下载仓库或使用以下命令。需要 Python 3.12 或更高版本。第一条 Python 命令从日志重新计算得分，第二条显示一道题的题目、评分标准、所有已记录的回答和得分。

```sh
git clone https://github.com/Anatomik5/modular-core.git
cd modular-core
python -m benchmarks.inspect05
python -m benchmarks.inspect05 f05
```

在 SQLite 题 **f05** 中，编程模型正确返回了 `5, 2`，两个更大的模型都答成了 `8, 5`。这是专用模型唯一一次纠正 8B 的错误。即使提前知道评分，从 8B 和两个专用模型的已有回答中逐题选出最佳答案，也只能得到 **19/32**。这个上限仅适用于已保存的回答和对应评分。

[实验方案](../../benchmarks/study05/protocol.md) · [原始回答与评分](../../benchmarks/study05/final/) · [复算代码](../../benchmarks/inspect05.py) · [继续研究的条件](roadmap.md)

## 快速开始

在仓库根目录执行以下命令。只需要 Python 3.12 及以上版本和标准库，无需下载模型权重，也无需联网。

```sh
python -m modular_core "Sum the even values in [7, 12, 4, 5]."
python -m examples.sensors
python -m unittest discover -s tests
```

| 命令 | 预期结果 |
|---|---|
| `modular_core` | 记录中的值为 `16`。调用模型之前就能查看所选运算和计算依据。 |
| `examples.sensors` | 样本的平均亮度为 `0.500`。移除虚拟手指模块后，只保留图像观测值。 |
| `unittest` | 82 项测试无需运行语言模型即可检查各组件。 |

内置规则目前只支持简短的英语和俄语请求，因此这里使用英语示例。路由器目前还不支持中文输入。

## 目前可用的功能

- **可替换模块。** 通过[统一接口](modules.md)注册自定义函数。示例涵盖计算、日期、库存查询和两种传感器。
- **可追溯的输入。** 数据总线会标记错误和冲突。你可以查看哪些记录送达了回答模型，也可以接入 SQLite 持久化存储。
- **本地推理。** 在 Windows 上，每个 Python 解释器同时只运行一个模型服务。[运行 GGUF 模型](architecture.md)。

## 查看模型选择

```sh
python -m modular_core.qualified "What does Python print(len([])) output?" --profile benchmarks/study05/profile.json
```

该命令无需加载权重即可显示选择结果。加上 `--models models.local.toml` 即可生成回答。[配置](modules.md) · [开发计划](roadmap.md)
