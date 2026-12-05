import json, time, urllib.request, statistics as st
URL="http://127.0.0.1:8888/v1/chat/completions"
P=("Write a detailed step-by-step explanation of how a hash map works, including collision handling, resizing, and time complexity. Be thorough.")
for i in range(8):
    b={"model":"GLM-5.3-Flash-EXL3","messages":[{"role":"user","content":P}],"max_tokens":400,"min_tokens":400,"temperature":0.7,"top_p":1,"top_k":20,
       "stream":True,"stream_options":{"include_usage":True},"chat_template_kwargs":{"enable_thinking":True}}
    ts=[]; n=0
    for line in urllib.request.urlopen(urllib.request.Request(URL,json.dumps(b).encode(),{"Content-Type":"application/json"}),timeout=300):
        if not line.startswith(b"data: {"): continue
        d=json.loads(line[6:]); t=time.time()
        for c in d.get("choices",[]):
            dl=c.get("delta",{})
            if dl.get("content") or dl.get("reasoning_content"): ts.append(t)
        if d.get("usage"): n=d["usage"]["completion_tokens"]
    g=[b-a for a,b in zip(ts,ts[1:])]; dur=ts[-1]-ts[0]
    big=sorted(g)[-3:]
    print(f"run {i}: {(n-1)/dur:5.1f} tok/s  chunks {len(ts)}  median gap {st.median(g)*1000:5.1f} ms  p95 {sorted(g)[int(len(g)*.95)]*1000:5.1f} ms  worst {[round(x*1000) for x in big]} ms", flush=True)
