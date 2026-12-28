[Русский](../modules.md) · [English](../en/modules.md) · [Deutsch](../de/modules.md) · **简体中文**

[概览](README.md)  ·  [开发计划](roadmap.md)  ·  [架构](architecture.md)  ·  **模块**  ·  [评测](benchmarks.md)  ·  [参与贡献](contributing.md)

> [!NOTE]
> 本页由 AI 辅助从俄语翻译，可能存在偏差。如有疑问，请以[俄文原版](../modules.md)为准。

# 接入模块

下例使用一个只匹配特定问题的查询函数。移除该函数后，模型会再次收到原始问题。整个过程无需修改核心。

```python
import json
from modular_core import Pipeline, Result

def stock(question):
    if question == "K7 套件中有多少个紧固件？":
        return Result("fact", "kit.fasteners", "12", "K7 / inventory")

app = Pipeline(tools=False)
app.hub.mount("stock", stock)
query = "K7 套件中有多少个紧固件？"
packet = app.inspect(query).packet
assert json.loads(packet.records[0])["value"] == "12"
app.hub.remove("stock")
assert app.inspect(query).prompt == query
```

## 接口约定

使用 `mount` 注册可信函数。函数接收字符串，返回 `Result`、符合[数据结构](../expert-result-v1.schema.json)的字典，或在没有可用数据时返回 `None`。来源名称由应用指定。函数与应用具有相同权限。

| 字段 | 含义 |
|---|---|
| `kind` | `fact`、`calculation`、`observation` 或 `inference` |
| `key` | 值的含义，例如 `image.mean`。相同的键会触发冲突检查。 |
| `value` | 字符串，最多 100 个 UTF-8 字节 |
| `basis` | 来源或方法，最多 200 个 UTF-8 字节 |
| `confidence` | 0 到 1 之间的数值。未知时使用 `None`。 |
| `vector` | 可选的 Python 附件，包含向量空间描述，不进入 JSON。 |

名称和键必须以小写 ASCII 字母开头，后续可使用小写 ASCII 字母、数字、点、连字符和下划线。最长 31 个字符。默认的 `tools` 占用 12 个槽位中的一个。使用 `Pipeline(tools=False)` 可以腾出全部 12 个槽位。

## 图像和触觉

[传感器示例](../../examples/sensors.py)计算单通道 8 位像素的平均亮度。识别物体需要单独的模块。

手指模拟每一步都会更新温度、负荷和适应程度。所有数值均无量纲。预设偏差成本函数为 `t² + 0.5 × load²`。强度等于接触力。不适程度和疼痛均为未知。这些信号不能用来判断主观体验或人体健康状况。状态变化后，请移除旧观测并接入新观测。

## 更换推理后端

向 `Pipeline(models=...)` 传入实现 `complete(alias, system, prompt, max_tokens=96)` 方法的对象。返回的字典包含字符串 `text` 和取值为 `eos` 或 `limit` 的 `stop` 字段。规划阶段只接受完整生成的结果。通过 `planner` 指定规划模型，通过 `answer(question, writer="...")` 切换回答模型。每个后端都需要单独验证离线运行、资源释放和使用上限。

调用 `Packet.vectors([space])` 时，权重指纹、引擎指纹、维度和提取方法必须一致。默认的文本后端不读取向量。

## 三个可选的专用模块

在默认配置中添加 `--specialists` 即可注册三个本地函数。查看记录无需模型权重。此选项不能与 `--plain` 同时使用。

```sh
python -m modular_core "Convert 9 KiB to bytes." --specialists
python -m modular_core "Increase 80 by 15%." --specialists
python -m modular_core "How many minutes between 08:40 and 10:12?" --specialists
```

单位换算覆盖公制长度与质量、时间及二进制存储单位。百分比计算支持求某数的百分之几、增加、减少及相对变化。跨越午夜时必须明确说明。操作数须为非负数。规则只识别有限的俄语和英语表达。未匹配时函数返回 `None`。查看 `packet.records` 即可确认提示是否已传递。

```python
from modular_core import Pipeline
from modular_core.experts.specialists import install

app = Pipeline()
install(app.hub)
packet = app.inspect("Increase 80 by 15%.").packet
assert len(packet.records) == 1
app.hub.remove("percentages")
assert not app.inspect("Increase 80 by 15%.").packet.records
```

## 自然表述与结果核对

在应用中创建 `GuidedPipeline`，或运行下方示例。不加 `--models` 时可以查看任务类型、提取的参数和模块记录。加上 `--models models.local.toml --writer writer` 即可使用本地模型。

```sh
python -m modular_core.guided "How many centimeters are in a roll of 3.4 m of fabric?"
```

`SemanticRouter` 根据词语和上下文选择任务类型。`ArgumentExtractor` 确定数字和单位所代表的含义，并向已有计算模块发送简短请求。两个组件均使用俄语和英语规则。遇到歧义时可能不会生成记录。

```python
from modular_core.guided import GuidedPipeline

app = GuidedPipeline()
request = app.inspect("How many centimeters are in a roll of 3.4 m of fabric?")
assert request.decision["guidance"]["route"] == "units"
check = app.verify(request, "34 cm")
assert check["status"] == "corrected" and "340 cm" in check["text"]
```

`AnswerVerifier` 将回答中的数值与一条可复算的记录进行比较。出现明确冲突时，它返回计算过程（`corrected`）。`supported` 表示结果一致，`uncertain` 表示回答不明确，`abstain` 表示依据不足。后三种情况下均保留原文。检查范围不包括完整推理或对问题的理解。

`answer()` 在 `raw_text` 中保存原始回答，在 `text` 中保存最终结果，在 `verification` 中保存判断和原因。可以分别替换 `router`、`extractor` 和 `verifier`。使用 `GuidedPipeline(verifier=None)` 即可关闭核对。原有的 `Pipeline` 应用保持不变。

## 咨询小模型

将[示例配置](../../examples/models.example.toml)复制到 `models.local.toml`，再填写本地路径。交互模式只需要 `writer` 和选中的 `reasoner`、`coder`。不提供配置文件时，命令只显示调用计划。

```sh
python -m modular_core.ensemble "Why do shadows change length during the day?"
python -m modular_core.ensemble "Why do shadows change length during the day?" --models models.local.toml
```

`Ensemble` 首先检查工具。如果已有记录或出现冲突，就跳过咨询。否则 `select` 按关键词、成本和注册顺序选择模型。`--budget 0` 关闭咨询，默认值为 `1`，设为 `2` 时可以使用两个成本均为 1 的来源。服务器依次加载模型。

```python
from modular_core.ensemble import Ensemble
from modular_core.guided import GuidedPipeline

app = Ensemble()
q = "Why do shadows change length during the day?"
job, = app.plan(q)
assert job.alias == "reasoner"
assert app.remember(job, {"text": "Consider the angle of sunlight.", "stop": "eos"})
assert not app.pending(q)
assert app.inspect(q).decision["ensemble"]["delivered"] == ["reasoner"]
app.buffer.clear()
assert app.inspect(q).prompt == GuidedPipeline().inspect(q).prompt
```

简短假设作为 `inference` 通过总线传递。格式检查可限制上下文大小，但无法保证内容正确。模型之间不交换隐藏状态。`AdviceBuffer` 在单次会话内最多保存 256 条记录。相同问题可以复用已有建议。更换权重时请修改 `revision` 或清空缓冲区。不同用户应使用各自的缓冲区。

## 如何选择合格的专用模型

`QualifiedPipeline` 在生成前选定一款模型。如果问题存在歧义或没有合格的候选者，则由基础模型回答。模型按顺序加载。即使没有权重，也可以查看路由结果。

```sh
python -m modular_core.qualified "What does Python print(1+2) output?" --profile benchmarks/study05/profile.json
```

要生成回答，请加上 `--models models.local.toml` 并设置[本地路径](../../examples/models.example.toml)。实验 05 的配置只允许 `eight` 作答。通过 SHA-256 将成绩与特定权重绑定。更换模型后需要重新评估。

在每个领域内，用相同顺序的 8 道题比较候选模型与基础模型。至少答对 5 道、净增至少 2 道，并且最多只能错掉 1 道基础模型答对的题。优先选择分数最高者。平分时依次比较退步题数、内存峰值和别名。下例使用模拟成绩。

```python
from modular_core.qualified import QualifiedPipeline, qualify

profile = qualify(
    base="general",
    peaks={"general": 4600, "specialist": 4300},
    budget_mib=7500,
    scores={"code": {
        "general":    [1, 0, 0, 1, 0, 0, 1, 0],
        "specialist": [1, 1, 0, 1, 1, 0, 1, 0],
    }},
)
pipeline = QualifiedPipeline(profile)
assert pipeline.route("Python: print(len([]))").alias == "specialist"
assert pipeline.route("Why is the sky blue?").alias == "general"
```

实测峰值用于筛选，进程限制由 Windows 执行。系统按规则识别领域，也可通过 `roles` 传入自定义判断函数。请勿使用最终测试集筛选模型。
