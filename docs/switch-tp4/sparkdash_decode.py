# Port of MiaAI-Lab/sparkDash server/collectors/DecodeBench.js (e6bf136), prose type:
# hash-map prompt ("Request ID: decode-i" prefix for >1 stream), max_tokens = min_tokens = 400, temperature 0.7,
# top_p 1, top_k 20, thinking on, 32-token warm-up; per stream decode = (completion_tokens - 1) / (last - first token);
# aggregate = total decode tokens / (latest last - earliest first).
import json, sys, threading, time, urllib.request
import os
URL = os.environ.get("URL", "http://127.0.0.1:8888/v1/chat/completions"); MODEL = os.environ.get("MODEL", "GLM-5.3-Flash-EXL3")
P = ("Write a detailed step-by-step explanation of how a hash map works, "
     "including collision handling, resizing, and time complexity. Be thorough.")
def body(prompt, n):
    return {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "max_tokens": n, "temperature": 0.7, "top_p": 1,
            "top_k": 20, "stream": True, "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"enable_thinking": True, "thinking": True, "thinking_mode": "enabled"}}
def stream(prompt, n, out, i, minn=None):
    b = body(prompt, n)
    if minn: b["min_tokens"] = minn
    t0 = time.time(); first = last = None; usage = None
    for line in urllib.request.urlopen(urllib.request.Request(URL, json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=360):
        if not line.startswith(b"data: {"): continue
        d = json.loads(line[6:]); t = time.time()
        for c in d.get("choices", []):
            dl = c.get("delta", {})
            if dl.get("content") or dl.get("reasoning_content"): first = first or t; last = t
        usage = d.get("usage") or usage
    out[i] = (t0, first, last, (usage or {}).get("completion_tokens", 0))
for n in [int(x) for x in sys.argv[1:]]:
    stream("Count from 1 to 10.", 32, {}, 0)                                       # warm-up
    prompts = [P] if n == 1 else [f"Request ID: decode-{i+1}\n{P}" for i in range(n)]
    res = {}; th = [threading.Thread(target=stream, args=(prompts[i], 400, res, i, 400)) for i in range(n)]
    [t.start() for t in th]; [t.join() for t in th]
    per = [(v[3] - 1) / (v[2] - v[1]) for v in res.values()]
    agg = sum(v[3] - 1 for v in res.values()) / (max(v[2] for v in res.values()) - min(v[1] for v in res.values()))
    print(f"C{n}: aggregate {agg:6.1f} tok/s, mean per stream {sum(per)/n:5.1f}, TTFT {1000*sum(v[1]-v[0] for v in res.values())/n:4.0f} ms", flush=True)
