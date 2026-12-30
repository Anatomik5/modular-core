**Русский** · [English](en/windows.md)

[Главная](../README.md)  ·  [План работ](../ROADMAP.md)  ·  [Архитектура](architecture.md)  ·  [Замеры](../benchmarks/README.md)  ·  [Как участвовать](../CONTRIBUTING.md)

# Запуск на Windows

Нужны Python 3.12 или новее, Git, около 11 ГБ на диске и примерно 7 ГБ свободной памяти для самой большой модели. Если памяти меньше, см. [таблицу ниже](#если-что-то-не-работает). Команды вводятся в PowerShell по одной.

> Проверено на ноутбуке с RTX 3060 (6 ГБ) и 16 ГБ памяти, llama.cpp b13815 для CUDA 12.4. Спорный вопрос с долгим размышлением занял 80 секунд. На Windows без видеокарты эта версия с настоящими моделями не запускалась.

## 1. Скачать программу

Новая версия ставится в отдельную папку, старая остаётся нетронутой.

```powershell
git clone -b claude/determined-hamilton-xeilum https://github.com/Anatomik5/modular-core.git modular-core-new
```

```powershell
cd modular-core-new
```

```powershell
python --version
```

```powershell
python -m unittest discover -s tests
```

Последняя команда должна закончиться словом `OK`.

## 2. Скачать модели

Вместе это около 10,3 ГБ. Если загрузка оборвалась, повторите ту же команду, она продолжится.

```powershell
mkdir weights
```

```powershell
curl.exe -L -C - -o weights/qwen3.5-4b.gguf https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/main/Qwen3.5-4B-Q4_K_M.gguf
```

```powershell
curl.exe -L -C - -o weights/gemma3-4b.gguf https://huggingface.co/unsloth/gemma-3-4b-it-GGUF/resolve/main/gemma-3-4b-it-Q4_K_M.gguf
```

```powershell
curl.exe -L -C - -o weights/seed-coder-8b.gguf https://huggingface.co/unsloth/Seed-Coder-8B-Instruct-GGUF/resolve/main/Seed-Coder-8B-Instruct-Q4_K_M.gguf
```

Qwen нужна обязательно, она основная. Gemma отвечает, когда основная модель сама с собой не согласна. Seed-Coder пишет программы. Уже скачанные файлы можно не качать, а указать путь к ним на следующем шаге.

## 3. Указать пути

```powershell
copy examples/models.example.toml models.local.toml
```

```powershell
notepad models.local.toml
```

**Если вы уже запускали прошлую версию,** откройте её `models.local.toml` и найдите строку `server`. Скопируйте в новый файл полный путь к этому `llama-server.exe`, косые черты пишите вперёд:

```toml
server = "C:/путь/к/llama-server.exe"
```

**Если `llama-server.exe` нет,** откройте [выпуски llama.cpp](https://github.com/ggml-org/llama.cpp/releases), скачайте архив для Windows x64 с пометкой `cpu` и распакуйте целиком в папку `bin`. Тогда строку `server` менять не нужно.

Если все три модели лежат в `weights`, остальное тоже можно не менять.

**Если есть видеокарта NVIDIA,** ответы будут намного быстрее. Нужна сборка llama.cpp для неё: на той же странице выпусков скачайте для Windows x64 архив с пометкой `cuda-12` и архив `cudart` той же версии. Распакуйте оба в одну папку и укажите `server` на `llama-server.exe` из неё. Затем уберите `#` перед двумя строками в конце файла:

```toml
[settings]
gpu = true
```

Если модель не помещается в видеопамять целиком, остаток считает процессор.

## 4. Проверить

```powershell
python -m modular_core --check --models models.local.toml
```

Программа по очереди запустит каждую модель. Так выглядит успех, секунды будут другими:

```text
first: OK, 12 s
second: OK, 11 s
coder: OK, 25 s
```

## 5. Задать вопрос

```powershell
python -m modular_core "В коробке 46 карт. Убрали 13, добавили 5. Сколько осталось?" --models models.local.toml
```

```powershell
python -m modular_core "Напиши на Python функцию, которая удваивает нечётные числа списка. Пример: double_odds([1, 2, 3]) == [2, 2, 6]" --models models.local.toml
```

Первый ответ должен быть 38. Во время решения видно, что делает каждая модель. Спорный вопрос может решаться до 30 минут, предел задаёт `minutes`. Параметр `--quick` отключает долгое размышление. `Ctrl+C` прерывает работу, а та же команда продолжает её.

## 6. Подключить чат

```powershell
python -m modular_core --serve --models models.local.toml
```

Не закрывайте это окно. В программе чата добавьте сервер, совместимый с OpenAI: адрес `http://127.0.0.1:8080/v1`, модель `modular-core`, ключ любой.

## Если что-то не работает

| Что видно | Что делать |
|---|---|
| `python` не найден или версия ниже 3.12 | Установите Python с [python.org](https://www.python.org/downloads/) и отметьте «Add python.exe to PATH» |
| `No such file` | Исправьте путь в `models.local.toml` |
| `Insufficient memory` | Закройте браузер и другие программы. Если не помогло для `coder`, удалите обе строки `coder` из файла настроек: программы будет писать Qwen |
| `Local server exited` | Проверьте, что рядом с `llama-server.exe` лежат все файлы из архива. Если они на месте, увеличьте `workspace_mib` до 3072 в `[settings]` или скачайте свежую сборку |
| `sees no graphics card` | `server` указывает на сборку без CUDA. Возьмите сборку `cuda-12` и архив `cudart` или удалите `gpu = true` |
| `Timed out waiting` | Повторите команду, второй запуск с диска обычно быстрее |
| Порт 8080 занят | Добавьте `--port 8090` и такой же порт в адрес чата |

В остальных случаях сохраните текст ошибки и вывод команды из шага 4.
