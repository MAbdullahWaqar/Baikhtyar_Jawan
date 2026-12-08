"""Read local model metadata and check inference; writes only beside this file."""
import json
import platform
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:11435"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(path, payload=None, timeout=180):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with OPENER.open(req, timeout=timeout) as response:
        return json.load(response)


if __name__ == "__main__":
    metadata = {"platform": platform.platform(), "server": BASE,
                "version": request("/api/version"), "models": request("/api/tags")}
    for key in ("hw.memsize", "machdep.cpu.brand_string"):
        metadata[key] = subprocess.check_output(["sysctl", "-n", key], text=True).strip()
    records = []
    for model in ("qwen3:4b-instruct-2507-q4_K_M", "gemma4:e2b"):
        record = {"model": model, "show": request("/api/show", {"model": model})}
        started = time.monotonic()
        try:
            record["response"] = request("/api/chat", {
                "model": model, "stream": False,
                "messages": [{"role": "user", "content": 'Return only {"ready":true}.'}],
                "format": "json", "think": False, "keep_alive": "5m",
                "options": {"temperature": 0, "seed": 42, "num_ctx": 4096,
                            "num_predict": 32, "top_p": 1, "top_k": 40, "repeat_penalty": 1},
            })
            record["loaded"] = request("/api/ps")
        except Exception as exc:
            record["error"] = str(exc)
            if hasattr(exc, "read"):
                record["error_body"] = exc.read().decode(errors="replace")[:1000]
        record["wall_seconds"] = time.monotonic() - started
        records.append(record)
        (ROOT / "environment.json").write_text(json.dumps({**metadata, "probes": records}, indent=2))
        print(model, "OK" if "response" in record else record.get("error_body", record.get("error")),
              round(record["wall_seconds"], 2), flush=True)
        try:
            request("/api/generate", {"model": model, "keep_alive": 0})
        except Exception:
            pass
