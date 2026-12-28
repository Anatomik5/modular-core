[Русский](../../README.md) · [English](../en/README.md) · [Deutsch](../de/README.md) · **简体中文**

![Modular Core](cover.svg)

**概览**  ·  [开发计划](roadmap.md)  ·  [架构](architecture.md)  ·  [模块](modules.md)  ·  [评测](benchmarks.md)  ·  [参与贡献](contributing.md)

> [!NOTE]
> 本页由 AI 辅助从俄语翻译，可能存在偏差。如有疑问，请以[俄文原版](../../README.md)为准。

**在你关心的任务上，普通笔记本电脑能达到更大模型的回答质量吗？** Modular Core 提供了一种验证方法。小型语言模型负责组织回答，专用模块分别负责计算、查表和处理传感器数据。需要多个语言模型时，本地运行环境会依次加载它们。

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
| `unittest` | 60 项测试无需运行语言模型即可检查各组件。 |

内置规则目前只支持简短的英语和俄语请求，因此这里使用英语示例。路由器目前还不支持中文输入。

## 目前可用的功能

- **可替换模块。** 通过[统一接口](modules.md)注册自定义函数。示例涵盖计算、日期、库存查询和两种传感器。
- **可追溯的输入。** 数据总线会标记错误和冲突。你可以查看哪些记录送达了回答模型，也可以接入 SQLite 持久化存储。
- **本地推理。** 在 Windows 上，每个 Python 解释器同时只运行一个模型服务。[运行 GGUF 模型](architecture.md)。

## 接入模块的 4B 能超过单独运行的 8B 吗？

在 32 道新题中，**接入模块的 4B 答对 25 道，单独运行的 8B 答对 18 道**。接入模块后，两款模型均答对 25 道。接入模块的 4B 与单独运行的 8B 之间的差异未达到预设的配对检验显著性阈值。在 4 道通用题上，四种配置均答对 2 道。

![模块对答题表现的影响](guided.svg)

[结果与局限](benchmarks.md) · [GuidedPipeline](modules.md)

## 增加专用模块有帮助吗？

新加入了单位换算、百分比和时间间隔计算。在 30 道新题上，**两个模型的得分均与原配置相同**。在 12 道目标问题中，新模块只识别出 2 道，而这两道题原本都能答对。

![新增模块的作用](scale.svg)

在另一组使用支持模板的测试中，12 条计算记录全部正确。4B 因此多答对了 1 道题，8B 多答对了 4 道。[单模型对比、延迟和内存](benchmarks.md)。

## 试用新模块

```sh
python -m modular_core "Decrease 150 by 20%." --specialists
```

在 `records` 中可以看到 `120`。省略此选项即可保留原配置。[接入示例](modules.md) · [开发计划](roadmap.md)
