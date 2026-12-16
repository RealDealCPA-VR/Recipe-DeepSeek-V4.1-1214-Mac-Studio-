"""End-to-end validation + benchmarks for the oMLX DeepSeek-V4.1-Flash endpoint.

Usage: python validate.py [--base URL] [--suite all|func|ctx|conc] [--ctx 32768,131072]
Reads the API key from ~/ai/secrets/omlx_api_key. Writes JSON results to ./results/ next to this script.
"""
import argparse, asyncio, json, random, re, subprocess, time
from pathlib import Path

import httpx

KEY = (Path.home() / "ai/secrets/omlx_api_key").read_text().strip()
MODEL = "deepseek-v4.1-flash"
RESULTS = {}


def mem_snapshot():
    """Wired/compressed/free memory from vm_stat plus oMLX process RSS (GB)."""
    out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
    page = int(re.search(r"page size of (\d+)", out).group(1))
    get = lambda k: int(re.search(rf"{k}:\s+(\d+)", out).group(1)) * page / 1e9
    rss = 0.0
    try:
        pid = httpx.get("http://127.0.0.1:8000/health", timeout=5).json()["pid"]
        rss = int(subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()) * 1024 / 1e9
    except Exception:  # noqa: BLE001
        pass
    return {"wired_gb": round(get("Pages wired down"), 1),
            "compressed_gb": round(get("Pages occupied by compressor"), 1),
            "free_gb": round(get("Pages free"), 1), "omlx_rss_gb": round(rss, 1)}


def client(base):
    return httpx.AsyncClient(base_url=base, timeout=httpx.Timeout(3600, connect=10),
                             headers={"Authorization": f"Bearer {KEY}"})


async def chat(c, messages, **kw):
    t = time.perf_counter()
    r = await c.post("/v1/chat/completions", json={"model": MODEL, "messages": messages, **kw})
    r.raise_for_status()
    return r.json(), time.perf_counter() - t


async def stream_chat(c, messages, **kw):
    """Returns (content, reasoning, ttft, total, completion_tokens, chunks)."""
    t0 = time.perf_counter(); ttft = None; content = reasoning = ""; usage = None; n = 0
    body = {"model": MODEL, "messages": messages, "stream": True,
            "stream_options": {"include_usage": True}, **kw}
    async with c.stream("POST", "/v1/chat/completions", json=body) as r:
        r.raise_for_status()
        async for line in r.aiter_lines():
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            ev = json.loads(data)
            if ev.get("usage"):
                usage = ev["usage"]
            for ch in ev.get("choices", []):
                d = ch.get("delta", {})
                piece = (d.get("content") or "") + (d.get("reasoning_content") or d.get("reasoning") or "")
                if piece:
                    n += 1
                    if ttft is None:
                        ttft = time.perf_counter() - t0
                content += d.get("content") or ""
                reasoning += d.get("reasoning_content") or d.get("reasoning") or ""
    total = time.perf_counter() - t0
    return content, reasoning, ttft, total, (usage or {}).get("completion_tokens"), n


# ---------------------------------------------------------------- functional
async def test_functional(c):
    res = {}
    # 1. Basic + models
    r = await c.get("/v1/models"); res["models"] = [m["id"] for m in r.json()["data"]]

    # 2. Reasoning (thinking mode, high effort) on a verifiable problem
    q = ("A train leaves at 09:47 and arrives at 14:13 the same day. It stopped for 3 stops of "
         "7 minutes each. What was the total moving time in minutes? Answer with just the number at the end.")
    j, dt = await chat(c, [{"role": "user", "content": q}], reasoning_effort="high", max_tokens=8192)
    m = j["choices"][0]["message"]
    ans = (m.get("content") or "").strip()
    res["reasoning"] = {"pass": "245" in ans.split()[-1] if ans else False, "answer_tail": ans[-80:],
                        "reasoning_chars": len(m.get("reasoning_content") or m.get("reasoning") or ""),
                        "usage": j.get("usage"), "secs": round(dt, 1)}

    # 3. Non-thinking mode (reasoning_effort none) responds directly
    j, dt = await chat(c, [{"role": "user", "content": "Reply with exactly: PONG"}],
                       reasoning_effort="none", max_tokens=32)
    m = j["choices"][0]["message"]
    res["no_think"] = {"pass": "PONG" in (m.get("content") or ""), "content": m.get("content"),
                       "reasoning_chars": len(m.get("reasoning_content") or m.get("reasoning") or ""),
                       "secs": round(dt, 2)}

    # 4. Streaming (code task => exercises MTP)
    content, reasoning, ttft, total, toks, n = await stream_chat(
        c, [{"role": "user", "content": "Write a Python function that parses ISO-8601 durations "
             "like P3DT4H12M into seconds, with tests. Code only."}],
        reasoning_effort="low", max_tokens=16384)
    res["streaming"] = {"pass": n > 5 and "def " in content, "chunks": n, "ttft_s": round(ttft or -1, 2),
                        "total_s": round(total, 1), "completion_tokens": toks,
                        "tok_per_s": round(toks / total, 1) if toks else None}

    # 5. Parallel tool calling + tool result round trip
    tools = [
        {"type": "function", "function": {"name": "get_weather", "description": "Current weather for a city",
         "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}},
        {"type": "function", "function": {"name": "get_time", "description": "Current local time for a city",
         "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}},
    ]
    msgs = [{"role": "user", "content": "Get both the weather and the local time for Tokyo and for Paris. "
             "Call all the tools you need in parallel in a single turn."}]
    j, dt = await chat(c, msgs, tools=tools, tool_choice="auto", reasoning_effort="low", max_tokens=4096)
    m = j["choices"][0]["message"]; calls = m.get("tool_calls") or []
    parsed_ok = all(json.loads(tc["function"]["arguments"]).get("city") for tc in calls)
    res["tool_calls"] = {"n_calls": len(calls), "finish_reason": j["choices"][0]["finish_reason"],
                         "calls": [(tc["function"]["name"], tc["function"]["arguments"]) for tc in calls],
                         "args_valid_json": parsed_ok, "secs": round(dt, 1)}
    fake = {"get_weather": {"Tokyo": "18C rain", "Paris": "9C clear"},
            "get_time": {"Tokyo": "02:14", "Paris": "18:14"}}
    msgs.append({"role": "assistant", "content": m.get("content") or "", "tool_calls": calls})
    for tc in calls:
        city = json.loads(tc["function"]["arguments"])["city"]
        msgs.append({"role": "tool", "tool_call_id": tc["id"],
                     "content": fake[tc["function"]["name"]].get(city, "unknown")})
    j, _ = await chat(c, msgs, tools=tools, reasoning_effort="low", max_tokens=4096)
    final = j["choices"][0]["message"].get("content") or ""
    res["tool_calls"]["round_trip_pass"] = all(s in final for s in ["18", "9", "02:14", "18:14"])
    res["tool_calls"]["pass"] = len(calls) == 4 and parsed_ok and res["tool_calls"]["round_trip_pass"]
    res["tool_calls"]["final"] = final[:300]

    # 6. Streaming tool calls
    tc_stream_names = []; args = {}
    body = {"model": MODEL, "messages": msgs[:1], "tools": tools, "stream": True,
            "reasoning_effort": "low", "max_tokens": 4096}
    async with c.stream("POST", "/v1/chat/completions", json=body) as r:
        async for line in r.aiter_lines():
            if line.startswith("data:") and line[5:].strip() != "[DONE]":
                for ch in json.loads(line[5:]).get("choices", []):
                    for tc in ch.get("delta", {}).get("tool_calls") or []:
                        i = tc.get("index", 0)
                        if tc.get("function", {}).get("name"):
                            tc_stream_names.append(tc["function"]["name"])
                        args[i] = args.get(i, "") + (tc.get("function", {}).get("arguments") or "")
    ok = all(json.loads(a).get("city") for a in args.values()) if args else False
    res["tool_calls_stream"] = {"pass": len(tc_stream_names) == 4 and ok, "names": tc_stream_names}

    # 7. Structured JSON output
    j, _ = await chat(c, [{"role": "user", "content": "Give the capital and population (millions, number) of Japan."}],
                      response_format={"type": "json_schema", "json_schema": {"name": "c", "schema": {
                          "type": "object", "properties": {"capital": {"type": "string"},
                          "population_m": {"type": "number"}}, "required": ["capital", "population_m"]}}},
                      reasoning_effort="none", max_tokens=256)
    try:
        o = json.loads(j["choices"][0]["message"]["content"]); res["json_schema"] = {"pass": o["capital"] == "Tokyo", "out": o}
    except Exception as e:  # noqa: BLE001
        res["json_schema"] = {"pass": False, "err": str(e), "raw": j["choices"][0]["message"]}
    return res


# ---------------------------------------------------------------- long context
FILLER = ("The archive ledger records routine maintenance of the northern aqueduct, noting valve "
          "inspections, sediment levels, and crew rotations without incident. ")


async def test_context(c, sizes):
    res = {}
    for target in sizes:
        code = f"{random.randint(100000, 999999)}"
        approx_words_per_tok = 0.75
        n_rep = int(target * approx_words_per_tok / len(FILLER.split()))
        parts = [FILLER] * n_rep
        pos = int(n_rep * 0.37)
        parts.insert(pos, f" IMPORTANT: the vault access code for section K-7 is {code}. ")
        prompt = "".join(parts) + "\n\nWhat is the vault access code for section K-7? Reply with only the code."
        before = mem_snapshot()
        content, reasoning, ttft, total, toks, _ = await stream_chat(
            c, [{"role": "user", "content": prompt}], reasoning_effort="none", max_tokens=64)
        after = mem_snapshot()
        r = await c.post("/v1/chat/completions", json={"model": MODEL, "max_tokens": 1,
                         "messages": [{"role": "user", "content": "hi"}], "reasoning_effort": "none"})
        res[str(target)] = {"pass": code in content, "answer": content.strip()[:40],
                            "ttft_s": round(ttft or -1, 1), "prefill_tok_per_s": round(target / ttft) if ttft else None,
                            "mem_before": before, "mem_after": after}
        print("ctx", target, res[str(target)], flush=True)
    return res


# ---------------------------------------------------------------- concurrency
TASKS = [
    "Implement an LRU cache class in Python with O(1) get/put and type hints, plus pytest tests.",
    "Write a Rust function that merges overlapping intervals; include unit tests.",
    "Refactor this into idiomatic TypeScript with proper types: function f(a){var r=[];for(var i=0;i<a.length;i++){if(a[i]%2==0)r.push(a[i]*2)}return r}",
    "Write a bash script that rotates log files older than 7 days into gzip archives, safely.",
    "Explain and implement Dijkstra's algorithm in Go with a binary heap.",
    "Write a SQL query to find the top 3 customers by revenue per month, with window functions, and explain it.",
    "Implement a thread-safe token bucket rate limiter in Java.",
    "Write a Python asyncio crawler with bounded concurrency and retry with backoff.",
]


async def one_job(c, i, max_tokens):
    msg = [{"role": "user", "content": TASKS[i % len(TASKS)] + f" (variant {i})"}]
    content, reasoning, ttft, total, toks, _ = await stream_chat(c, msg, reasoning_effort="low",
                                                                  max_tokens=max_tokens, temperature=1.0)
    return {"ttft": ttft, "total": total, "toks": toks or 0}


async def test_concurrency(c, levels, max_tokens=1024):
    res = {}
    for n in levels:
        t0 = time.perf_counter()
        peak = mem_snapshot()
        jobs = [asyncio.create_task(one_job(c, i, max_tokens)) for i in range(n)]
        sampler_done = False

        async def sampler():
            nonlocal peak
            while not sampler_done:
                s = mem_snapshot()
                if s["wired_gb"] > peak["wired_gb"]:
                    peak = s
                await asyncio.sleep(2)
        st = asyncio.create_task(sampler())
        out = await asyncio.gather(*jobs)
        sampler_done = True; await st
        wall = time.perf_counter() - t0
        toks = sum(o["toks"] for o in out)
        res[str(n)] = {"concurrent": n, "wall_s": round(wall, 1), "total_tokens": toks,
                       "aggregate_tok_per_s": round(toks / wall, 1),
                       "per_stream_tok_per_s": round(sum(o["toks"] / max(o["total"] - (o["ttft"] or 0), 1e-6) for o in out) / n, 1),
                       "mean_ttft_s": round(sum(o["ttft"] or 0 for o in out) / n, 2),
                       "max_ttft_s": round(max(o["ttft"] or 0 for o in out), 2), "peak_mem": peak}
        print("conc", res[str(n)], flush=True)
    return res


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--suite", default="all")
    ap.add_argument("--ctx", default="8192,32768,131072")
    ap.add_argument("--conc", default="1,4,8,16")
    ap.add_argument("--max-tokens", type=int, default=1024)
    a = ap.parse_args()
    async with client(a.base) as c:
        RESULTS["base"] = a.base
        RESULTS["mem_idle"] = mem_snapshot()
        if a.suite in ("all", "func"):
            RESULTS["functional"] = await test_functional(c)
            print(json.dumps(RESULTS["functional"], indent=1), flush=True)
        if a.suite in ("all", "ctx"):
            RESULTS["context"] = await test_context(c, [int(x) for x in a.ctx.split(",")])
        if a.suite in ("all", "conc"):
            RESULTS["concurrency"] = await test_concurrency(c, [int(x) for x in a.conc.split(",")], a.max_tokens)
    out = Path(__file__).resolve().parent / "results"; out.mkdir(exist_ok=True)
    f = out / f"{a.suite}-{time.strftime('%Y%m%d-%H%M%S')}.json"
    f.write_text(json.dumps(RESULTS, indent=1)); print("saved", f)


if __name__ == "__main__":
    asyncio.run(main())
