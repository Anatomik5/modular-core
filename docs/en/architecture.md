[Русский](../architecture.md) · **English** · [Deutsch](../de/architecture.md) · [简体中文](../zh-CN/architecture.md)

[Overview](README.md)  ·  [Roadmap](roadmap.md)  ·  **Architecture**  ·  [Modules](modules.md)  ·  [Benchmarks](benchmarks.md)  ·  [Contributing](contributing.md)

# Architecture and local inference

```mermaid
flowchart LR
    Q["Question"] --> T["Built-in operations"]
    T --> V["Validation"]
    Q --> E["Registered functions"]
    E --> B["Results bus"]
    V --> B
    Q --> C["Context assembly"]
    B --> C
    C --> W["Writer"]
    W --> A["Answer"]
```

## Request lifecycle

1. The [application](../../modular_core/pipeline.py) accepts a single line up to 200 UTF-8 bytes. The filter blocks some private markers and control delimiters. It cannot guarantee anonymity.
2. The built-in `tools` provider selects an operation. When rules are insufficient, a configured planner may suggest an expression or label. The host checks the request binding, operands and allowed operations. It may accept, recompute or discard a result.
3. The bus calls registered functions in order. Each decides whether it has relevant data. An exception in one provider leaves the rest available. Conflicting values for the same key are all excluded. Registration order determines priority when space runs out.
4. The question, JSON records and guidance share a 1100-byte budget. Calculation guidance costs space only when a `tools` record is delivered. With no records the writer gets the original question.
5. Inspect the writer input via `inspect().prompt`. Check `packet.records` and `packet.skipped` for delivery and omissions. A writer can misstate correct data. Final text verification is still open.

## Memory and model switching

![One active server](slot.svg)

Each request gets an in-memory bus. For persistence the host can create a separate `MemoryBus` with `SQLiteStore` and grant ports read or write access to selected scopes. The store survives writer changes. Transcripts and memory retrieval remain application responsibilities. SQLite stores plaintext.

## Run GGUF on Windows

Copy the [sample configuration](../../examples/models.example.toml) to `models.local.toml` at the repository root. Set paths to a trusted `llama-server.exe` build and GGUF files relative to the configuration file. The first two calls require `server` and `models.writer`. The third also uses `models.planner`.

```powershell
python -m modular_core "What is 17 * 23?" --models models.local.toml
python -m modular_core "What is 17 * 23?" --models models.local.toml --plain
python -m modular_core "A box held 46 cards. We removed 13. How many are left?" --models models.local.toml --planner planner
```

The first command uses modules, the second sends the question directly and the third enables the planner. Select a different writer with `--writer`. Each CLI invocation creates its own pool.

**Resource limits.** One active server per Python interpreter. A Windows Job caps the server and launcher together at 50% CPU and 512 MiB of committed memory. GPU use is disabled. Mapped weights and the host application require additional RAM.

The [adapter](../../modular_core/runtime/gguf.py) uses `127.0.0.1` with a random port and an ephemeral secret. The server must support `--offline`, `--device none`, `--reasoning off` and `--no-webui`. Each model uses one GGUF file. The context holds 512 tokens. Passing the byte check does not guarantee a fit after tokenization.

## Project layout

| Path | Purpose |
|---|---|
| `modular_core/core/` | Bus, memory, cache and result format |
| `modular_core/experts/` | Calculations, calendar, inventory and finger dynamics |
| `modular_core/routing/` | Operation selection and validation |
| `modular_core/pipeline.py` | Application composition and prompt assembly |
| `modular_core/runtime/` | GGUF loading and Windows resource limits |
| `examples/` | Sensor demo and sample configuration |
| `tests/` | Offline tests without weights |
| `benchmarks/` | Historical model comparison |
