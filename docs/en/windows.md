[Русский](../windows.md) · **English**

[Overview](README.md)  ·  [Roadmap](roadmap.md)  ·  [Architecture](architecture.md)  ·  [Benchmarks](benchmarks.md)  ·  [Contributing](contributing.md)

# Running on Windows

You need Python 3.12 or newer, Git, about 11 GB of disk space and roughly 7 GB of free memory for the largest model. With less memory see [the table below](#if-something-does-not-work). Enter the commands in PowerShell one at a time.

> Tested on a laptop with an RTX 3060 (6 GB) and 16 GB of memory, llama.cpp b13815 for CUDA 12.4. A disputed question with long thinking took 80 seconds. Without a graphics card this version has not been run on Windows with real models.

## 1. Get the program

The new version goes into its own folder, an old one stays untouched.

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

The last command must end with `OK`.

## 2. Get the models

About 10.3 GB together. If a download breaks off, repeat the same command and it continues.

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

Qwen is required, it is the main model. Gemma answers when the main model disagrees with itself. Seed-Coder writes programs. Files you already have need no download, give their paths in the next step.

## 3. Set the paths

```powershell
copy examples/models.example.toml models.local.toml
```

```powershell
notepad models.local.toml
```

**If you ran the previous version,** open its `models.local.toml` and find the `server` line. Copy the full path of that `llama-server.exe` into the new file, with forward slashes:

```toml
server = "C:/path/to/llama-server.exe"
```

**If you have no `llama-server.exe`,** open the [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases), download the Windows x64 archive marked `cpu` and unpack all of it into the `bin` folder. The `server` line then stays as it is.

If all three models are in `weights`, nothing else needs a change.

**With an NVIDIA card** answers come much faster. It needs its own llama.cpp build: on the same releases page get the Windows x64 archive marked `cuda-12` and the `cudart` archive of the same version. Unpack both into one folder and point `server` at the `llama-server.exe` in it. Then remove `#` from two lines at the end of the file:

```toml
[settings]
gpu = true
```

If a model does not fit into video memory, the processor handles the rest.

## 4. Check

```powershell
python -m modular_core --check --models models.local.toml
```

The program starts every model in turn. Success looks like this, with other times:

```text
first: OK, 12 s
second: OK, 11 s
coder: OK, 25 s
```

## 5. Ask

```powershell
python -m modular_core "A box held 46 cards. We removed 13 and added 5. How many are left?" --models models.local.toml
```

```powershell
python -m modular_core "Write a Python function that doubles the odd numbers of a list. Example: double_odds([1, 2, 3]) == [2, 2, 6]" --models models.local.toml
```

The first answer should be 38. You see what each model is doing. A disputed question may take up to 30 minutes, `minutes` sets the limit. `--quick` turns long thinking off. `Ctrl+C` interrupts the work and the same command continues it.

## 6. Connect a chat program

```powershell
python -m modular_core --serve --models models.local.toml
```

Keep this window open. In the chat program add an OpenAI-compatible server: address `http://127.0.0.1:8080/v1`, model `modular-core`, any key.

## If something does not work

| What you see | What to do |
|---|---|
| `python` is not found or older than 3.12 | Install Python from [python.org](https://www.python.org/downloads/) and tick "Add python.exe to PATH" |
| `No such file` | Correct the path in `models.local.toml` |
| `Insufficient memory` | Close the browser and other programs. If that does not help `coder`, delete both `coder` lines from the settings: Qwen will write programs |
| `Local server exited` | Make sure all files of the archive are next to `llama-server.exe`. If they are, raise `workspace_mib` to 3072 in `[settings]` or get a fresh build |
| `sees no graphics card` | `server` points at a build without CUDA. Get the `cuda-12` build and the `cudart` archive, or remove `gpu = true` |
| `Timed out waiting` | Repeat the command, the second load from disk is usually faster |
| Port 8080 is taken | Add `--port 8090` and use the same port in the chat address |

Otherwise keep the error text and the output of step 4.
