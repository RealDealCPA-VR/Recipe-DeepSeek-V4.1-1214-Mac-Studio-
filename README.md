<div align="center">

<img src="assets/hero.svg" alt="DeepSeek V4.1 Flash on a Mac Studio: boot log, DSpark guesses and 77 tok/s decode" width="100%">

# DeepSeek V4.1 Flash 1214 on a Mac Studio

**A 763B-parameter frontier model. Full 1M-token context. ~60–80 tok/s. One desktop, no cloud.**

![Model](https://img.shields.io/badge/model-763B%20·%20FP4%2FFP8-338ced?style=for-the-badge)
![Context](https://img.shields.io/badge/context-1M%20tokens-338ced?style=for-the-badge)
![Decode](https://img.shields.io/badge/decode-77%20tok%2Fs-0aac23?style=for-the-badge)
![Concurrent](https://img.shields.io/badge/32%20streams-169%20tok%2Fs-0aac23?style=for-the-badge)
<br>
![Hardware](https://img.shields.io/badge/M5%20Ultra-512%20GB-333333?style=for-the-badge&logo=apple&logoColor=white)
![Engine](https://img.shields.io/badge/oMLX-0.8.5-333333?style=for-the-badge)
![API](https://img.shields.io/badge/API-OpenAI%20compatible-333333?style=for-the-badge)

[Speeds](#speeds) · [Thinking modes](#three-thinking-modes-one-copy-of-the-weights) · [Recipe](#recipe) · [Using it](#using-it)

</div>

---

A tested recipe for serving DeepSeek-V4.1-Flash-1214 on a **Mac Studio (M5 Ultra, 512 GB unified memory)** as a persistent OpenAI-compatible endpoint for coding agents. The weights stay exactly as published (native FP4/FP8, no requantization). The 189 GiB of Engram tables live on the SSD, and the embedded **DSpark** multi-token prediction head roughly **doubles decode speed**.

| | |
|---|---|
| Decode, single stream | **77 tok/s** code · **59–61 tok/s** real agent turns with 37K context · 52 tok/s free prose |
| Decode, 32 at once | **~169 tok/s** combined |
| Context | **1,048,576 tokens**, verified with a needle test at ~1M |
| Prefill | up to **~5,000 tok/s** (256K prompt in 52 s) |
| Memory | ~316 GB wired at idle, ~330 GB peak at 32 concurrent; +2.1 GB KV at 1M context |
| DSpark MTP | 67–70% of guessed tokens accepted, **~2.2 tokens per step**, ~5% overhead |
| Recovery | back serving within ~35 s after a crash; starts at boot |

---

## Credit: what this recipe is (and isn't)

This repo is the **setup**, not the model or the engine. The heavy lifting was done by others:

- **Model:** [`mlx-community/DeepSeek-V4.1-Flash-1214-oQ4e-ngram-mtp`](https://huggingface.co/mlx-community/DeepSeek-V4.1-Flash-1214-oQ4e-ngram-mtp), revision `8dcf1c38117b3cdcc7acbe2602848a732f1af33e`. A lossless repack of DeepSeek's release: MXFP4 experts, MXFP8 attention and shared weights, FP8 Engram tables, a DSpark MTP head and the vision encoder. 476.75 GiB.
- **Engine:** [oMLX](https://github.com/jundot/omlx) 0.8.5 on Apple MLX 0.32.5. oMLX implements Engram SSD offload, DSpark speculative decoding, CED prefill and the DeepSeek V4.1 reasoning and tool-call parser.

What's here: the settings tuned by benchmark, a boot-time service with a watchdog, private-network-only access, three thinking-mode model names served from one copy of the weights, and the test suite that produced every number on this page.

---

## Speeds

All measured on the endpoint itself (M5 Ultra, 512 GB, macOS 27.2), with `bench/validate.py` and the server log. Raw JSON is in [`bench/results/`](bench/results/).

### Decode, one request

<img src="assets/decode.svg" alt="Decode tok/s: code 77, agent turn 60, prose 52, without DSpark about 28" width="100%">

| Workload | tok/s | Note |
|---|---|---|
| Code generation (streamed) | **77–83** | Code is predictable, so DSpark guesses are kept more often |
| Real agent turns, 36–39K context, ending in tool calls | **59–61** | From the server log of a coding agent in use |
| Creative prose | **52** | Least predictable text, fewest guesses kept |
| Estimated without DSpark | ~27–30 | Derived from the log's step timing, not measured directly |

DSpark log line for a typical agent turn:

```
MTP finish=filter tokens=3672 cycles=1605 tok/cycle=2.29 accept=2013/2873 (70.1%)
depth[d1=1166/1589,d2=580/866,d3=209/316,d4=49/89,d5=9/13]
timing[backbone=56139.6ms mtp=2611.7ms ...]
```

### Concurrency (coding prompts, low reasoning effort, 1,024 output tokens each)

<img src="assets/concurrency.svg" alt="Combined tok/s by concurrent requests: 1→63, 4→85, 8→127, 16→165, 24→154, 32→169" width="100%">

| Concurrent | Combined tok/s | Per stream | Mean / max TTFT |
|---|---|---|---|
| 1 | 63 (code: 83) | 70 | 0.4 s |
| 4 | 85 | 27 | 2.3 / 3.4 s |
| 8 | 127 | 17 | 1.8 / 4.1 s |
| 16 | 165 | 11 | 2.7 / 7.1 s |
| 24, cap 16 | 162 | 14 | 28 / **94 s** (queued) |
| 24, cap 32 | 154 | 7 | 4.4 / 7.0 s |
| 32, cap 32 | **169** | 6 | 3.2 / 7.9 s |

Combined throughput levels off at about 165–170 tok/s from 16 streams. The cap is set to **32** so short tool turns never queue behind long generations. It costs no throughput and almost no memory.

### Long context (needle retrieval, all found)

| Prompt | Time to first token | Prefill tok/s |
|---|---|---|
| 8K | 2.8 s | ~2,900 |
| 32K | 8.5 s | ~3,850 |
| 128K | 27 s | ~4,780 |
| 256K | 52 s | ~5,060 |
| ~1M | 527 s | ~1,900 |

**Prefix cache:** a 120K-token prompt took 106 s cold, **4.1 s** on the next turn and **0.8 s** after that. Agent loops resend the same history, so this matters more than raw prefill speed.

### Functional checks (all pass)

Reasoning (correct answer) · thinking off (direct answer in 0.2–0.9 s) · streaming · **4 parallel tool calls** in one turn with valid JSON and a correct round trip · streamed tool calls · JSON-schema output enforced by grammar.

---

## Three thinking modes, one copy of the weights

| Model id | Behaviour |
|---|---|
| `deepseek-v4.1-flash` | Normal. Thinks by default (`high`); clients can send `reasoning_effort` (`none`, `low`, `high`, `max`, or 1–100) |
| `deepseek-v4.1-flash-think` | Thinking always on at `max` effort. Locked on the server, so client settings can't turn it off |
| `deepseek-v4.1-flash-fast` | Thinking always off. Locked on the server |

Same question to each ("Is 391 a prime number?"):

| Model | Reasoning tokens | Answer |
|---|---|---|
| normal | 29 | No, 391 = 17 × 23 ✅ |
| `-think` | 91 | No, 391 = 17 × 23 ✅ |
| `-fast` | 0 | "Yes, 391 is prime" ❌ |

`-fast` is quick but wrong here. Use it for chat and simple edits, not for anything that needs reasoning.

How it works: oMLX's exposed profiles ([`config/add_thinking_aliases.py`](config/add_thinking_aliases.py)) set `enable_thinking` and `reasoning_effort` and lock them with `forced_ct_kwargs`. DeepSeek V4.1's template reads `enable_thinking`, not `thinking`. oMLX names profiles `model:profile`; [`launcher/omlx_launch.py`](launcher/omlx_launch.py) swaps the colon for a hyphen inside the running process, without editing oMLX's files. If a future oMLX renames that method, it refuses to start rather than quietly reverting the names.

---

## Recipe

### Requirements
- Mac Studio with **512 GB** unified memory (Apple's Metal cap is 480 GB; this uses ~316–330 GB)
- **~480 GB free on the internal SSD** for weights, plus up to 400 GB for the prefix cache. Engram reads come from the SSD, so use the internal drive.
- Python 3.12 and [`uv`](https://github.com/astral-sh/uv). Tailscale is optional, for remote access.

The scripts assume this layout. `omlx-run.sh` honours `OMLX_VENV` if your venv lives elsewhere.

```
~/ai/models/DeepSeek-V4.1-Flash-1214-oQ4e-ngram-mtp/   weights
~/ai/environments/omlx/                                 venv
~/ai/secrets/omlx_api_key                               generated API key (mode 600)
~/ai/logs/                                              service logs
```

### 1. Install oMLX 0.8.5
Download `omlx-0.8.5-cp312-cp312-macosx_15_0_universal2.whl` from the oMLX v0.8.5 GitHub release. It ships precompiled Metal kernels, so Xcode isn't needed. Check its sha256 against the release, then:

```bash
uv venv --python 3.12 ~/ai/environments/omlx
uv pip install --python ~/ai/environments/omlx/bin/python \
  ./omlx-0.8.5-cp312-cp312-macosx_15_0_universal2.whl \
  xgrammar==0.2.9 apache-tvm-ffi==0.1.11      # grammar extra: enforces JSON schemas
```

Without the grammar extra, `response_format` schemas fall back to prompt instructions only.

### 2. Download the checkpoint (pinned revision)
```bash
hf download mlx-community/DeepSeek-V4.1-Flash-1214-oQ4e-ngram-mtp \
  --revision 8dcf1c38117b3cdcc7acbe2602848a732f1af33e \
  --local-dir ~/ai/models/DeepSeek-V4.1-Flash-1214-oQ4e-ngram-mtp
```
After it finishes, check all 90 files against the sizes in the Hugging Face manifest.

### 3. Configure
```bash
git clone https://github.com/RealDealCPA-VR/Recipe-DeepSeek-V4.1-1214-Mac-Studio-.git ~/ai/recipe
cd ~
~/ai/environments/omlx/bin/python -I ~/ai/recipe/config/configure_omlx.py        # [max_concurrent=32] [max_context=native]
~/ai/environments/omlx/bin/python -I ~/ai/recipe/config/add_thinking_aliases.py  # optional: -think / -fast
```

**Settings written by `configure_omlx.py`:**

| Setting | Value | Why |
|---|---|---|
| Bind | `127.0.0.1:8000`, API key required | Never on the LAN. Tailscale fronts it |
| `max_concurrent_requests` | 32 | No queueing for agent swarms (see table) |
| `chunked_prefill`, `concurrent_priority` | on, `balanced` | Long prompts don't stall other streams |
| SSD prefix cache | `~/.omlx/cache`, 400 GB | Repeat turns are near-instant |
| `deepseek_v41_engram_ssd_offload` | on | 189 GiB of tables mmap'd from SSD. The only way it fits |
| `mtp_enabled` | on | DSpark, adaptive depth |
| Context | native 1,048,576 | |
| Sampling | temperature 1.0, top_p 1.0, max_tokens 131072 | DeepSeek's recommendation |

**Left off on purpose (accuracy over marginal speed):** TurboQuant KV compression, `activation_fp16_enabled` (fp16 underflows `rms_norm_eps=1e-20`), A8 prefill, MoE expert offload (the experts fit in RAM anyway).

### 4. Run as a boot-time service
```bash
sudo ~/ai/recipe/system/install-daemon.sh
curl -s localhost:8000/health
```
- `local.omlx` is a LaunchDaemon that starts at boot, before login, and runs as your user. It uses `KeepAlive`, a 30 s throttle, `caffeinate -is` to block sleep, and `HF_HUB_OFFLINE=1`.
- `local.omlx-watchdog` runs as root every 60 s and restarts the server after 3 failed `/health` checks. A `503` while loading counts as alive.
- The model loads in ~30 s. Restart with `sudo launchctl kickstart -k system/local.omlx`. Remove with `sudo ~/ai/recipe/system/uninstall-daemon.sh`.

### 5. Reach it privately over Tailscale (optional)
```bash
tailscale serve --bg --tcp=8000 tcp://127.0.0.1:8000
```
Use **TCP mode**. HTTP mode matches only the MagicDNS hostname and returns `404 page not found` to clients that connect by 100.x IP. Never enable Funnel. The standalone Tailscale app only connects after login, so turn on macOS auto-login if the Mac must be reachable after a reboot.

### 6. Validate
```bash
cd ~ && ~/ai/environments/omlx/bin/python -I ~/ai/recipe/bench/validate.py --suite all
```

---

## Using it

```python
from openai import OpenAI
c = OpenAI(base_url="http://<your-mac>:8000/v1", api_key=open("/path/to/omlx_api_key").read().strip())
c.chat.completions.create(
    model="deepseek-v4.1-flash",          # or -think / -fast
    messages=[{"role": "user", "content": "Refactor this function..."}],
    tools=[...], stream=True,
    extra_body={"reasoning_effort": "high"},
)
```

- Endpoints: `/v1/chat/completions`, `/v1/completions`, `/v1/responses`, `/v1/messages` (Anthropic format), `/v1/models`, `/health`.
- Reasoning text comes back in `reasoning_content` (`delta.reasoning_content` when streaming).
- Parallel tool calls arrive in a single `tool_calls` array.
- Images work through OpenAI `image_url` parts.

## Repo layout

```
config/configure_omlx.py        writes ~/.omlx/settings.json + model_settings.json (idempotent, keeps the key)
config/add_thinking_aliases.py  creates the -think / -fast profiles
launcher/omlx-run.sh            what launchd runs
launcher/omlx_launch.py         starts oMLX with hyphenated profile names
system/                         LaunchDaemon template, watchdog, install / uninstall
bench/validate.py               functional, long-context and concurrency suites
bench/results/                  raw benchmark JSON
```

## Optional tuning
- `sudo sysctl iogpu.wired_limit_mb=498073` raises the Metal cap from 480 to ~498 GB. It wasn't needed at the measured load and doesn't survive a reboot.
- Benchmark fixed DSpark depths (2, 3 or 4) against the adaptive default on your own workload.
- Upgrade to oMLX 0.8.6 once it's stable, then rerun `validate.py` to compare.

---

<div align="center"><sub>Animations are plain SVG + CSS in <code>assets/</code>. Every number comes from the live endpoint; the no-DSpark figure is an estimate.</sub></div>
