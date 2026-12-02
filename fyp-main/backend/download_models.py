import os
import sys
from huggingface_hub import hf_hub_download

MODELS_DIR = os.path.join(os.path.dirname(__file__), "models")
os.makedirs(MODELS_DIR, exist_ok=True)

models_to_download = [
    {
        "repo_id": "unsloth/Qwen3-4B-Instruct-2507-GGUF",
        "filename": "Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
        "ollama_tag": "qwen3:4b-instruct-2507-q4_K_M",
        "role": "Resource Agent"
    },
    {
        "repo_id": "unsloth/gemma-4-E4B-it-GGUF",
        "filename": "gemma-4-E4B-it-Q4_K_M.gguf",
        "ollama_tag": "gemma4:e4b",
        "role": "Pedagogical Agent"
    }
]

for m in models_to_download:
    dest_path = os.path.join(MODELS_DIR, m["filename"])
    print(f"\n==================================================")
    print(f"Downloading {m['role']} model: {m['filename']}")
    print(f"Repository: {m['repo_id']}")
    print(f"Target path: {dest_path}")
    print(f"==================================================")
    
    if os.path.exists(dest_path):
        print(f"File already exists at {dest_path}, skipping download.")
    else:
        downloaded = hf_hub_download(
            repo_id=m["repo_id"],
            filename=m["filename"],
            local_dir=MODELS_DIR,
            local_dir_use_symlinks=False
        )
        print(f"Downloaded successfully to: {downloaded}")

print("\nAll downloads finished successfully!")
