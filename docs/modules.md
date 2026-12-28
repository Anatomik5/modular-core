**Русский** · [English](en/modules.md) · [Deutsch](de/modules.md) · [简体中文](zh-CN/modules.md)

[Главная](../README.md)  ·  [План работ](../ROADMAP.md)  ·  [Архитектура](architecture.md)  ·  **Модули**  ·  [Замеры](../benchmarks/README.md)  ·  [Как участвовать](../CONTRIBUTING.md)

# Подключение модулей

В примере справочник отвечает на один конкретный вопрос. После отключения функции модель снова получает исходный текст. Править ядро для этого не требуется.

```python
import json
from modular_core import Pipeline, Result

def stock(question):
    if question == "Сколько креплений в наборе K7?":
        return Result("fact", "kit.fasteners", "12", "K7 / inventory")

app = Pipeline(tools=False)
app.hub.mount("stock", stock)
query = "Сколько креплений в наборе K7?"
packet = app.inspect(query).packet
assert json.loads(packet.records[0])["value"] == "12"
app.hub.remove("stock")
assert app.inspect(query).prompt == query
```

## Что возвращает функция

Метод `mount` регистрирует доверенную функцию, которая принимает строку и возвращает `Result`, словарь по [схеме](expert-result-v1.schema.json) или `None` при отсутствии данных. Имя источника присваивает приложение. Код выполняется с его правами.

| Поле | Значение |
|---|---|
| `kind` | `fact`, `calculation`, `observation` или `inference` |
| `key` | Смысл значения, например `image.mean`. Совпадение ключей включает проверку конфликтов. |
| `value` | Строка до 100 байт UTF-8 |
| `basis` | Источник или метод, до 200 байт UTF-8 |
| `confidence` | От 0 до 1 или `None`, если оценка неизвестна |
| `vector` | Необязательное вложение Python с описанием пространства. В JSON не попадает. |

Имена и ключи начинаются со строчной латинской буквы. Далее допустимы строчные латинские буквы, цифры, точки, дефисы и подчёркивания. Максимум 31 символ. Из 12 слотов стандартная сборка занимает один под `tools`. Вызов `Pipeline(tools=False)` освобождает все 12.

## Изображение и касание

[Пример с датчиками](../examples/sensors.py) вычисляет среднюю яркость одноканальных 8-битных пикселей. Для распознавания объектов понадобится другой модуль.

Шаг симуляции пальца обновляет температуру, нагрузку и адаптацию. Шкалы безразмерные. Заданная функция отклонения равна `t² + 0.5 × load²`. Интенсивность равна силе контакта. Неприятность и боль неизвестны. Эти величины не позволяют судить о переживаниях или здоровье человека. При смене состояния снимите старое наблюдение и подключите новое.

## Другой движок

Передайте в `Pipeline(models=...)` объект с методом `complete(alias, system, prompt, max_tokens=96)`. Результат содержит строку `text` и поле `stop` со значением `eos` или `limit`. Для планирования принимаются только завершённые ответы. Аргумент `planner` выбирает планировщик, а `answer(question, writer="...")` выбирает модель ответа. У нового движка отдельно проверьте работу без сети, выгрузку и лимиты.

Для `Packet.vectors([space])` должны совпасть отпечатки весов и движка, размерность и способ извлечения. Стандартный текстовый движок векторы не читает.

## Три дополнительных специалиста

Флаг `--specialists` подключает три локальные функции к обычной сборке. Веса для проверки записей не нужны. Одновременный выбор `--plain` запрещён.

```sh
python -m modular_core "Convert 9 KiB to bytes." --specialists
python -m modular_core "Increase 80 by 15%." --specialists
python -m modular_core "How many minutes between 08:40 and 10:12?" --specialists
```

Перевод единиц поддерживает метрические длину и массу, время и двоичные единицы данных. Проценты охватывают долю числа, увеличение, уменьшение и относительное изменение. Для интервала с переходом через полночь нужно явно указать следующие сутки. Операнды неотрицательные. Правила распознают ограниченный набор формулировок на русском и английском. При отсутствии совпадения функция возвращает `None`. Проверьте `packet.records`, чтобы понять, поступила ли подсказка.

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

## Запрос своими словами и проверка результата

Подключите `GuidedPipeline` вместо `Pipeline` в приложении или вызовите пример из терминала. Без `--models` видны выбранная задача, преобразованные аргументы и запись специалиста. Для локальной модели добавьте `--models models.local.toml --writer writer`.

```sh
python -m modular_core.guided "В рулоне 3,4 м ткани. Сколько это в сантиметрах?"
```

`SemanticRouter` выбирает тип задачи по словам и контексту. `ArgumentExtractor` определяет роли чисел и единиц и передаёт короткий запрос прежнему вычислителю. Оба компонента используют правила для русского и английского. Для неоднозначного запроса запись может отсутствовать.

```python
from modular_core.guided import GuidedPipeline

app = GuidedPipeline()
request = app.inspect("В рулоне 3,4 м ткани. Сколько это в сантиметрах?")
assert request.decision["guidance"]["route"] == "units"
check = app.verify(request, "Ответ 34 см.")
assert check["status"] == "corrected" and "340 cm" in check["text"]
```

`AnswerVerifier` сопоставляет числовой итог с одним воспроизводимым расчётом. При явном расхождении он возвращает расчёт (`corrected`). `supported` означает совпадение результата, `uncertain` — неясный ответ, `abstain` — недостаточно оснований для проверки. Последние три состояния сохраняют текст. Само объяснение и правильность понимания вопроса остаются за границами этой проверки.

`answer()` сохраняет исходный текст в `raw_text`, итог в `text`, а решение и причину в `verification`. Передайте свой `router`, `extractor` или `verifier` по отдельности. Отключить проверку можно через `GuidedPipeline(verifier=None)`. Остальные приложения продолжают использовать `Pipeline` без изменений.

## Консультации малых моделей

Скопируйте [пример конфигурации](../examples/models.example.toml) в `models.local.toml` и укажите локальные пути. Для интерактивного режима достаточно основной модели `writer` и выбранных консультантов `reasoner`, `coder`. Без файла команда только показывает план.

```sh
python -m modular_core.ensemble "Why do shadows change length during the day?"
python -m modular_core.ensemble "Why do shadows change length during the day?" --models models.local.toml
```

`Ensemble` сначала проверяет доступные инструменты. При готовой записи или конфликте он пропускает консультацию. В остальных случаях `select` учитывает ключевые слова, стоимость и порядок регистрации. `--budget 0` отключает советы, `1` задан по умолчанию, `2` допускает два источника с единичной стоимостью. Один сервер загружает модели по очереди.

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

Короткая гипотеза передаётся через шину как `inference`. Ограничения формата защищают размер контекста, достоверность вывода остаётся неизвестной. Обмена скрытыми состояниями между моделями нет. `AdviceBuffer` хранит до 256 записей в текущем сеансе. Повторный идентичный запрос может использовать сохранённый совет. При замене весов меняйте `revision` или очищайте буфер. Не используйте один буфер для разных пользователей.

## Как допустить специалиста к ответу

`QualifiedPipeline` назначает одного исполнителя до генерации. На неоднозначном запросе или при отсутствии допущенного кандидата отвечает основная модель. Веса загружаются по очереди. Решение можно посмотреть без весов.

```sh
python -m modular_core.qualified "What does Python print(1+2) output?" --profile benchmarks/study05/profile.json
```

Для запуска добавьте `--models models.local.toml` и укажите [пути к локальным моделям](../examples/models.example.toml). Профиль из испытания 05 допускает только `eight`. Проверка SHA-256 привязывает оценку к конкретному файлу весов. После смены модели проведите квалификацию заново.

В каждой области сравните кандидатов с основной моделью на одинаковых восьми задачах в одном порядке. Порог допуска — минимум пять верных ответов, преимущество минимум в два и максимум одна потеря. Из прошедших кандидатов выбирается самый точный. При равенстве учитываются потери, измеренная память и имя. Пример ниже использует условные оценки.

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

Измеренный пик служит критерием отбора. Лимит процесса контролирует Windows. Запросы распознаются по правилам. Свои области можно передать через `roles` как словарь функций. Не используйте итоговую выборку для выбора кандидата.
