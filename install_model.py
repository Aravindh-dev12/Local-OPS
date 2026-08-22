from pathlib import Path
from urllib.request import Request, urlopen

URL = (
    "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/"
    "resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf?download=true"
)

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "models" / "qwen2.5-1.5b-instruct-q4_k_m.gguf"
OUT.parent.mkdir(parents=True, exist_ok=True)

MIN_BYTES = 800_000_000

if OUT.exists() and OUT.stat().st_size >= MIN_BYTES:
    print(f"Model already installed: {OUT}")
    raise SystemExit(0)

print("Downloading Qwen2.5-1.5B-Instruct Q4_K_M for local inference.")
print("This is a one-time model download. Normal inference is local afterward.")

req = Request(URL, headers={"User-Agent": "Local-OPS-Pulse/0.1"})
with urlopen(req) as response, open(OUT, "wb") as f:
    total = int(response.headers.get("Content-Length", "0") or 0)
    done = 0
    while True:
        chunk = response.read(1024 * 1024)
        if not chunk:
            break
        f.write(chunk)
        done += len(chunk)
        if total:
            print(f"\r{done / total:6.1%}", end="", flush=True)

print(f"\nSaved: {OUT}")
