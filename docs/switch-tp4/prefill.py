import json, urllib.request, time, random
words="ridge harbor lantern copper meadow signal quartz willow ember canyon falcon orchard prism tundra violet marble beacon cedar".split()
import os
for target in [int(x) for x in os.environ.get("SIZES","16000,64000").split(",")]:
    random.seed(target + int(time.time()))
    text = " ".join(random.choice(words) for _ in range(int(target * 0.75)))
    b = {"model": "GLM-5.3-Flash-EXL3", "temperature": 0, "max_tokens": 1, "chat_template_kwargs": {"enable_thinking": False},
         "messages": [{"role": "user", "content": text + "\n\nHow many times does the word falcon appear? Answer with a number."}]}
    t = time.time()
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8888/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=900))
    dt = time.time() - t; u = r["usage"]; pt = u["prompt_tokens"]
    print(f"{pt} prompt tokens (cached {u.get('prompt_tokens_details', {}).get('cached_tokens')}): {dt:.1f} s, {pt/dt:,.0f} tok/s", flush=True)
