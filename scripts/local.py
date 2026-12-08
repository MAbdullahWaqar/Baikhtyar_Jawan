#!/usr/bin/env python3
"""Prepare/run the local stack. Only --download-models downloads model weights."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import venv
import zipfile
from contextlib import suppress
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
BACKEND = ROOT / "fyp-main" / "backend"
MEMORY = ROOT / "services" / "learner_memory"
RUNTIME = json.loads((ROOT / "scripts" / "runtime.json").read_text())
MODELS = RUNTIME["models"]
WINDOWS = os.name == "nt"
ALIAS = "learner-backbone"


def executable(directory: Path, name: str) -> Path:
    return (
        directory
        / ("Scripts" if WINDOWS else "bin")
        / (name + ".exe" if WINDOWS else name)
    )


def run(command, *, env=None, cwd=ROOT, capture=False):
    # Do not echo command arguments: database credentials may be among them.
    return subprocess.run(
        [str(item) for item in command],
        cwd=cwd,
        env=env,
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
    )


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(url: str, path: Path, expected: str):
    if path.is_file() and sha256(path) == expected:
        return
    print(f"Downloading {path.name} ...", flush=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".partial")
    with (
        urllib.request.urlopen(url, timeout=60) as source,
        partial.open("wb") as output,
    ):
        shutil.copyfileobj(source, output)
    if sha256(partial) != expected:
        raise RuntimeError(f"Checksum mismatch for {path.name}; download not installed")
    partial.replace(path)


def extract(archive: Path, directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as bundle:
            for member in bundle.infolist():
                target = (directory / member.filename).resolve()
                if not target.is_relative_to(directory.resolve()):
                    raise RuntimeError("Unsafe archive path")
            bundle.extractall(directory)
    else:
        with tarfile.open(archive) as bundle:
            bundle.extractall(directory, filter="data")


def prepare_uv() -> str:
    if available := shutil.which("uv"):
        return available
    tools = LOCAL / "tools"
    binary = executable(tools, "uv")
    if not binary.exists():
        venv.create(tools, with_pip=True)
        run([executable(tools, "python"), "-m", "pip", "install", "uv==0.12.5"])
    return str(binary)


def prepare_node(env: dict) -> str:
    if node := shutil.which("node"):
        major = int(
            run([node, "--version"], capture=True)
            .stdout.strip()
            .lstrip("v")
            .split(".")[0]
        )
        if major >= 22 and shutil.which("npm"):
            return shutil.which("npm")
    system = {"Linux": "linux", "Darwin": "darwin", "Windows": "win"}.get(
        platform.system()
    )
    arch = {"x86_64": "x64", "AMD64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(
        platform.machine()
    )
    if not system or not arch:
        raise RuntimeError("Install Node.js 22+ with npm for this platform")
    version = RUNTIME["node_version"]
    name = f"node-{version}-{system}-{arch}"
    filename = name + (".zip" if WINDOWS else ".tar.gz")
    folder = LOCAL / "node" / name
    if not folder.exists():
        base = f"https://nodejs.org/dist/{version}"
        with urllib.request.urlopen(base + "/SHASUMS256.txt", timeout=60) as response:
            checksums = dict(
                (parts[1], parts[0])
                for line in response.read().decode().splitlines()
                if len(parts := line.split()) == 2
            )
        archive = LOCAL / "downloads" / filename
        download(base + "/" + filename, archive, checksums[filename])
        extract(archive, LOCAL / "node")
    bindir = folder if WINDOWS else folder / "bin"
    env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
    # Invoke npm's JS entry point directly: portable on Windows without shell=True.
    npm_cli = folder / (
        "node_modules/npm/bin/npm-cli.js"
        if WINDOWS
        else "lib/node_modules/npm/bin/npm-cli.js"
    )
    return str(npm_cli)


def npm_command(npm: str, env: dict) -> list[str]:
    if npm.endswith(".js"):
        return [shutil.which("node", path=env["PATH"]), npm]
    if WINDOWS and npm.endswith(".cmd"):
        return [
            shutil.which("node", path=env["PATH"]),
            str(Path(npm).parent / "node_modules/npm/bin/npm-cli.js"),
        ]
    return [npm]


def select_backend(requested: str) -> str:
    if requested != "auto":
        return requested
    if platform.system() == "Darwin":
        return "metal"
    return "cuda" if shutil.which("nvidia-smi") else "cpu"


def prepare_llama(args) -> Path:
    if args.llama_server:
        path = args.llama_server.expanduser().resolve()
        if not path.is_file():
            raise RuntimeError(
                "--llama-server must point to a b11429 llama-server executable"
            )
        return path
    system = {"Linux": "linux", "Darwin": "macos", "Windows": "windows"}.get(
        platform.system()
    )
    arch = platform.machine().lower()
    if (system == "macos" and arch not in {"arm64", "aarch64"}) or (
        system != "macos" and arch not in {"x86_64", "amd64"}
    ):
        raise RuntimeError(
            "No bundled runtime for this architecture; provide --llama-server"
        )
    key = f"{system}-{select_backend(args.backend)}"
    if key not in RUNTIME["assets"]:
        raise RuntimeError("Unsupported OS/backend combination; provide --llama-server")
    directory = LOCAL / "runtime" / key
    for filename, digest in RUNTIME["assets"][key]:
        stamp = directory / (filename + ".installed")
        if not stamp.exists():
            archive = LOCAL / "downloads" / filename
            download(
                f"https://github.com/ggml-org/llama.cpp/releases/download/{RUNTIME['llama_release']}/{filename}",
                archive,
                digest,
            )
            extract(archive, directory)
            stamp.write_text(digest)
    name = "llama-server.exe" if WINDOWS else "llama-server"
    matches = list(directory.rglob(name))
    if len(matches) != 1:
        raise RuntimeError("Runtime archive did not contain exactly one llama-server")
    return matches[0]


def local_env() -> dict:
    LOCAL.mkdir(exist_ok=True)
    config = LOCAL / "local.env"
    if not config.exists():
        password = secrets.token_hex(24)
        values = {
            "MONGODB_URI": "mongodb://127.0.0.1:27018",
            "MONGODB_DB": "baikhtyar_local",
            "BJ_MEMORY_DATABASE_URL": f"postgresql://baikhtyar_memory:{password}@127.0.0.1:55433/baikhtyar_memory",
            "BJ_MEMORY_EMBEDDING_CACHE": str(LOCAL / "models" / "learner-embeddings"),
            "BJ_RAG_DIRECTORY": str(LOCAL / "rag"),
            "LLAMA_CPP_BASE_URL": "http://127.0.0.1:8080/v1",
            "LLAMA_CPP_MODEL": ALIAS,
            "LLAMA_CPP_CONTEXT_TOKENS": "8192",
            "LLAMA_CPP_TIMEOUT_SECONDS": "180",
            "NEXT_PUBLIC_API_URL": "http://127.0.0.1:5000",
            "CORS_ORIGIN": "http://localhost:3000,http://127.0.0.1:3000",
            "TAVILY_API_KEY": "",
            "BJ_LOCAL_POSTGRES_PASSWORD": password,
            "BJ_SESSION_SECRET": secrets.token_urlsafe(32),
        }
        config.write_text(
            "".join(f'{key}="{value}"\n' for key, value in values.items())
        )
        if not WINDOWS:
            config.chmod(0o600)
    env = os.environ.copy()
    # Simple generated KEY="value" file, also consumable with python-dotenv.
    for line in config.read_text().splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            env.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    if not env.get("BJ_SESSION_SECRET"):
        # Older checkouts can add a signing key without rewriting their local.env.
        key_file = LOCAL / "session-secret"
        if not key_file.exists():
            with tempfile.NamedTemporaryFile(mode="w", dir=LOCAL, delete=False) as handle:
                handle.write(secrets.token_urlsafe(32))
            try:
                os.link(handle.name, key_file)
            except FileExistsError:
                pass
            finally:
                Path(handle.name).unlink()
        env["BJ_SESSION_SECRET"] = key_file.read_text(encoding="utf-8").strip()
    env.update(
        {
            "UV_CACHE_DIR": str(LOCAL / "uv-cache"),
            "npm_config_cache": str(LOCAL / "npm-cache"),
            "HF_HOME": str(BACKEND / "models" / ".hf_cache"),
            "SENTENCE_TRANSFORMERS_HOME": str(BACKEND / "models" / ".hf_cache"),
            "RAG_DEVICE": os.getenv("RAG_DEVICE", "cpu"),
            "LANGSMITH_TRACING": "false",
            "ANONYMIZED_TELEMETRY": "false",
            "PORT": "5000",
        }
    )
    # npm does not consistently inherit uppercase proxy variables on all platforms.
    if proxy := env.get("HTTPS_PROXY") or env.get("https_proxy"):
        env.setdefault("npm_config_https_proxy", proxy)
    if proxy := env.get("HTTP_PROXY") or env.get("http_proxy"):
        env.setdefault("npm_config_proxy", proxy)
    # All children, including the memory worker, use exactly the same server.
    for suffix, shared in {
        "URL": "LLAMA_CPP_BASE_URL",
        "MODEL": "LLAMA_CPP_MODEL",
        "CONTEXT_TOKENS": "LLAMA_CPP_CONTEXT_TOKENS",
    }.items():
        env[
            "BJ_MEMORY_" + ("LLAMA_" + suffix if suffix in {"URL", "MODEL"} else suffix)
        ] = env[shared]
    if env.get("LLAMA_CPP_API_KEY"):
        env["BJ_MEMORY_LLAMA_API_KEY"] = env["LLAMA_CPP_API_KEY"]
    return env


def prepare(args, env: dict):
    uv = prepare_uv()
    memory_env = env | {"UV_PROJECT_ENVIRONMENT": str(LOCAL / "memory-venv")}
    print(
        "Preparing pinned memory environment and backend dependencies ...", flush=True
    )
    run(
        [uv, "sync", "--frozen", "--no-dev", "--python", "3.12", "--project", MEMORY],
        env=memory_env,
    )
    constraints = LOCAL / "memory-constraints.txt"
    run(
        [
            uv,
            "export",
            "--frozen",
            "--no-dev",
            "--no-emit-project",
            "--project",
            MEMORY,
            "--output-file",
            constraints,
        ],
        env=memory_env,
        capture=True,
    )
    backend_venv = LOCAL / "backend-venv"
    if not executable(backend_venv, "python").exists():
        run([uv, "venv", "--python", "3.12", backend_venv], env=env)
    run(
        [
            uv,
            "pip",
            "install",
            "--python",
            executable(backend_venv, "python"),
            "--constraint",
            constraints,
            "--requirement",
            BACKEND / "requirements.txt",
            "--editable",
            MEMORY,
        ],
        env=env,
    )
    npm = None if args.backend_only else npm_command(prepare_node(env), env)
    package_stamp = LOCAL / "npm-lock.sha256"
    lock_digest = sha256(ROOT / "fyp-main" / "package-lock.json")
    if not args.backend_only and (
        not (ROOT / "fyp-main" / "node_modules").is_dir()
        or not package_stamp.exists()
        or package_stamp.read_text() != lock_digest
    ):
        print("Preparing frontend (npm ci) ...", flush=True)
        run(npm + ["ci", "--no-audit", "--no-fund"], env=env, cwd=ROOT / "fyp-main")
        package_stamp.write_text(lock_digest)
    server = prepare_llama(args)
    # Runtime libraries can be in separate archive subdirectories.
    library_paths = {str(server.parent)}
    library_root = server.parent if args.llama_server else LOCAL / "runtime"
    for pattern in ("*.so*", "*.dll"):
        library_paths.update(str(path.parent) for path in library_root.rglob(pattern))
    if args.library_dir:
        library_paths.add(str(args.library_dir.expanduser().resolve()))
    key = "PATH" if WINDOWS else "LD_LIBRARY_PATH"
    env[key] = os.pathsep.join(sorted(library_paths)) + os.pathsep + env.get(key, "")
    return server, npm


def verify_models(args, env: dict):
    model = (
        args.model_file.expanduser().resolve()
        if args.model_file
        else LOCAL / "models" / MODELS[args.model]["filename"]
    )
    expected = MODELS[args.model]
    if not model.is_file() or model.stat().st_size != expected["size"]:
        raise RuntimeError(
            "Model missing/incomplete. Run this script with --download-models, or provide --model-file"
        )
    # Verify once per path/size/mtime, never accept a different checkpoint silently.
    marker = LOCAL / "model-verified.json"
    signature = {
        "path": str(model),
        "size": model.stat().st_size,
        "mtime": model.stat().st_mtime_ns,
        "sha256": expected["sha256"],
    }
    if not marker.exists() or json.loads(marker.read_text()) != signature:
        print("Verifying GGUF checksum ...", flush=True)
        if sha256(model) != expected["sha256"]:
            raise RuntimeError(
                "GGUF checksum does not match the selected text-only model"
            )
        marker.write_text(json.dumps(signature))
    run(
        [
            executable(LOCAL / "memory-venv", "python"),
            "-c",
            "import sys; from pathlib import Path; from baikhtyar_memory.embeddings import verify_model; verify_model(Path(sys.argv[1]))",
            env["BJ_MEMORY_EMBEDDING_CACHE"],
        ],
        env=env,
    )
    return model


def download_models(args, env: dict):
    manifest = MODELS[args.model]
    # Only the exact GGUF; no snapshot of a multimodal repository, no mmproj.
    run(
        [
            executable(LOCAL / "memory-venv", "python"),
            "-c",
            "import sys; from huggingface_hub import hf_hub_download; hf_hub_download(repo_id=sys.argv[1], revision=sys.argv[2], filename=sys.argv[3], local_dir=sys.argv[4])",
            manifest["repository"],
            manifest["revision"],
            manifest["filename"],
            LOCAL / "models",
        ],
        env=env,
    )
    run(
        [
            executable(LOCAL / "memory-venv", "bj-memory"),
            "prefetch-embeddings",
            "--directory",
            env["BJ_MEMORY_EMBEDDING_CACHE"],
        ],
        env=env,
    )
    verify_models(args, env)
    print(
        "Models downloaded and verified. Stopping here; run again without --download-models to start."
    )


def port_free(port: int):
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError(
                f"Port {port} is already in use; no existing process was stopped"
            )


class Stack:
    def __init__(self, env):
        self.env = env
        self.children = []
        self.containers = []
        self.logs = []
        self.engine = None

    def spawn(self, name, command, cwd=ROOT):
        print(f"Starting {name} ...", flush=True)
        (LOCAL / "logs").mkdir(exist_ok=True)
        output = (LOCAL / "logs" / (name + ".log")).open("a")
        self.logs.append(output)
        kwargs = (
            {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
            if WINDOWS
            else {"start_new_session": True}
        )
        process = subprocess.Popen(
            [str(c) for c in command],
            cwd=cwd,
            env=self.env,
            stdout=output,
            stderr=subprocess.STDOUT,
            **kwargs,
        )
        self.children.append((name, process))

    def check_children(self):
        for name, process in self.children:
            if process.poll() is not None:
                raise RuntimeError(
                    f"{name} exited ({process.returncode}); inspect .local/logs/{name}.log"
                )

    def wait_http(self, url, timeout=180):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.check_children()
            try:
                with urllib.request.urlopen(url, timeout=2) as response:
                    if response.status == 200:
                        return
            except (urllib.error.URLError, TimeoutError):
                pass
            time.sleep(1)
        raise RuntimeError(f"Service did not become ready: {url}")

    def container(self, kind, port, internal_port, image, variables=()):
        if not self.engine:
            self.engine = shutil.which("docker") or shutil.which("podman")
        if not self.engine:
            raise RuntimeError(
                "Install/start Docker Desktop or Podman; databases need a container engine"
            )
        checkout = hashlib.sha256(str(ROOT).encode()).hexdigest()[:10]
        name = f"bj-{checkout}-{kind}"
        label = "org.baikhtyar.checkout"
        result = subprocess.run(
            [self.engine, "container", "inspect", name], text=True, capture_output=True
        )
        if result.returncode == 0:
            details = json.loads(result.stdout)[0]
            if details["Config"].get("Labels", {}).get(label) != checkout:
                raise RuntimeError(f"Container {name} does not belong to this checkout")
            if not details["State"]["Running"]:
                port_free(port)
                run([self.engine, "start", name], capture=True)
                self.containers.append(name)
            # Already-running owned containers are reused and left running on exit.
        else:
            port_free(port)
            image_status = subprocess.run(
                [self.engine, "image", "inspect", image],
                capture_output=True,
                check=False,
            )
            if image_status.returncode:
                print(f"Preparing {kind} database image ...", flush=True)
                run([self.engine, "pull", "--quiet", image], capture=True)
            command = [
                self.engine,
                "run",
                "--detach",
                "--pull=never",
                "--name",
                name,
                "--label",
                f"{label}={checkout}",
                "--publish",
                f"127.0.0.1:{port}:{internal_port}",
                "--volume",
                f"{name}-data:{'/var/lib/postgresql/data' if kind == 'postgres' else '/data/db'}",
            ]
            for variable in variables:
                command.extend(["--env", variable])
            run(command + [image], capture=True)
            self.containers.append(name)
        return name

    def close(self):
        for _, process in reversed(self.children):
            if process.poll() is None:
                if WINDOWS:
                    # Includes npm/Next children; never target unrelated processes.
                    subprocess.run(
                        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                        capture_output=True,
                    )
                else:
                    with suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    if not WINDOWS:
                        with suppress(ProcessLookupError):
                            os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
        for name in reversed(self.containers):
            subprocess.run(
                [self.engine, "stop", "--time", "10", name], capture_output=True
            )
        for output in self.logs:
            output.close()
        print(
            "Local processes stopped. Database containers/volumes and files were preserved."
        )


def start(args, env, server, npm, model):
    stack = Stack(env)
    try:
        for key, expected in {
            "LLAMA_CPP_BASE_URL": "http://127.0.0.1:8080/v1",
            "LLAMA_CPP_MODEL": ALIAS,
            "LLAMA_CPP_CONTEXT_TOKENS": "8192",
            "MONGODB_URI": "mongodb://127.0.0.1:27018",
        }.items():
            if env[key] != expected:
                raise RuntimeError(
                    f"Managed startup requires default {key}; use manual startup for a custom topology"
                )
        for port in (5000, 8080, 8081) if args.backend_only else (3000, 5000, 8080, 8081):
            port_free(port)
        postgres = stack.container(
            "postgres",
            55433,
            5432,
            RUNTIME["postgres_image"],
            (
                "POSTGRES_USER=baikhtyar_memory",
                "POSTGRES_DB=baikhtyar_memory",
                "POSTGRES_PASSWORD=" + env["BJ_LOCAL_POSTGRES_PASSWORD"],
            ),
        )
        mongo = stack.container("mongo", 27018, 27017, RUNTIME["mongo_image"])
        for name, command in (
            (postgres, ["pg_isready", "-U", "baikhtyar_memory"]),
            (
                mongo,
                [
                    "mongosh",
                    "--quiet",
                    "--eval",
                    "quit(db.adminCommand('ping').ok ? 0 : 1)",
                ],
            ),
        ):
            deadline = time.monotonic() + 90
            while subprocess.run(
                [stack.engine, "exec", name] + command, capture_output=True
            ).returncode:
                if time.monotonic() >= deadline:
                    raise RuntimeError("Database did not become ready")
                time.sleep(1)
        stack.spawn(
            "llama",
            [
                server,
                "-m",
                model,
                "--no-mmproj",
                "--alias",
                ALIAS,
                "--host",
                "127.0.0.1",
                "--port",
                "8081",
                "-c",
                "8192",
                "-np",
                "1",
                "-ngl",
                "0" if select_backend(args.backend) == "cpu" else "99",
                "--cache-type-k",
                "q8_0",
                "--cache-type-v",
                "q8_0",
                "--flash-attn",
                "on",
                "--jinja",
                "--no-webui",
                "--cache-ram",
                "1024",
            ]
            + (
                ["--api-key", env["LLAMA_CPP_API_KEY"]]
                if env.get("LLAMA_CPP_API_KEY")
                else []
            ),
        )
        stack.wait_http("http://127.0.0.1:8081/health")
        env["BJ_LLAMA_UPSTREAM_URL"] = "http://127.0.0.1:8081"
        env["BJ_UPSTREAM_MODEL"] = ""
        env["PREFER_INFERENCE_GATEWAY"] = "1"
        stack.spawn(
            "inference-gateway",
            [executable(LOCAL / "backend-venv", "python"), "inference_gateway.py"],
            cwd=BACKEND,
        )
        stack.wait_http("http://127.0.0.1:8080/health")
        memory = executable(LOCAL / "memory-venv", "bj-memory")
        run([memory, "init-db"], env=env)
        # Prefer upgraded LlamaIndex Hybrid KB (chroma_v2); only seed fallback MiniLM if absent.
        if not (BACKEND / "data" / "chroma_v2").is_dir():
            run(
                [
                    executable(LOCAL / "backend-venv", "python"),
                    "-c",
                    "import json; from pathlib import Path; from unified_rag import UnifiedRAG; r=UnifiedRAG(); "
                    "r.add_chunks(json.loads(Path('10_BTEC_Curriculum_Chunks.json').read_text())) if r.count()==0 else None",
                ],
                env=env,
                cwd=BACKEND,
            )
        stack.spawn(
            "backend",
            [executable(LOCAL / "backend-venv", "python"), "app.py"],
            cwd=BACKEND,
        )
        stack.wait_http("http://127.0.0.1:5000/api/health")
        stack.spawn("memory-worker", [memory, "worker"])
        if not args.backend_only:
            stack.spawn(
                "frontend",
                npm + ["run", "dev", "--", "--hostname", "127.0.0.1", "--port", "3000"],
                cwd=ROOT / "fyp-main",
            )
            stack.wait_http("http://127.0.0.1:3000", timeout=240)
        print(
            (
                "Ready: backend-only | "
                if args.backend_only
                else "Ready: http://localhost:3000 | "
            )
            + "API :5000 | inference queue :8080 | llama.cpp :8081 | memory worker running.\n"
            "Ctrl+C stops this launch. Private logs/config are in .local/.",
            flush=True,
        )
        while True:
            stack.check_children()
            time.sleep(1)
    finally:
        stack.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--setup-only",
        action="store_true",
        help="Install dependencies/runtime; no weights or services",
    )
    mode.add_argument(
        "--download-models",
        action="store_true",
        help="Download selected text GGUF + CPU embeddings, then exit",
    )
    parser.add_argument(
        "--backend-only",
        action="store_true",
        help="Skip Node/frontend; run API, inference and memory only",
    )
    parser.add_argument("--model", choices=["12b-q4", "e4b-q8"], default="12b-q4")
    parser.add_argument(
        "--model-file",
        type=Path,
        help="Reuse an existing verified GGUF without copying it",
    )
    parser.add_argument(
        "--llama-server", type=Path, help="Reuse an existing b11429 executable"
    )
    parser.add_argument(
        "--library-dir", type=Path, help="Additional CUDA runtime library directory"
    )
    parser.add_argument(
        "--backend", choices=["auto", "cuda", "cpu", "metal"], default="auto"
    )
    args = parser.parse_args()
    env = local_env()
    try:
        server, npm = prepare(args, env)
        if args.setup_only:
            print(
                "Dependencies/runtime prepared. No model weights downloaded and no services started."
            )
        elif args.download_models:
            download_models(args, env)
        else:
            start(args, env, server, npm, verify_models(args, env))
    except KeyboardInterrupt:
        pass
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        # Do not dump credentials in CalledProcessError command arguments.
        print(
            f"Local setup failed: {str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
