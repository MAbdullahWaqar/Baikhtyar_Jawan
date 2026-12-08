"""Local command-line integration; it is not an unauthenticated HTTP service."""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

from .config import Settings
from .embeddings import LocalEmbeddings, model_manifest, prefetch_model, verify_model
from .llm import local_chat_model
from .schemas import Interaction
from .service import MemoryService


async def execute(args):
    settings = Settings.from_env()
    embeddings = LocalEmbeddings(settings.embedding_cache, settings.embedding_model)
    if settings.embedding_dimensions != 384 or settings.embedding_revision != model_manifest()["revision"]:
        raise ValueError("Pinned MiniLM embeddings require their recorded revision and 384 dimensions")
    if args.command == "worker":
        # Fail before claiming a job if this machine has not downloaded the embeddings.
        verify_model(settings.embedding_cache)
        async with (
            local_chat_model(settings) as model,
            MemoryService.open(settings, model=model, embeddings=embeddings) as service,
        ):
            if args.once:
                result = await service.process_one()
                print(result.model_dump_json() if result else "null")
            else:
                await service.run_worker()
        return
    async with MemoryService.open(
        settings, model=None, embeddings=embeddings, initialize=args.command == "init-db"
    ) as service:
        if args.command == "init-db":
            print("Memory database initialized")
        elif args.command == "record":
            interaction = Interaction.model_validate_json(args.file.read_text())
            result = await service.record_interaction(**interaction.model_dump())
            print(result.model_dump_json())
        elif args.command == "context":
            result = await service.get_learner_context(args.learner_id, args.query)
            print(result.model_dump_json())
        elif args.command == "interaction":
            result = await service.get_interaction(args.learner_id, args.interaction_id)
            print(json.dumps(result, default=str, ensure_ascii=False))
        elif args.command == "retry":
            print(json.dumps(await service.retry_interaction(args.learner_id, args.interaction_id)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db")
    prefetch = sub.add_parser("prefetch-embeddings", help="Explicit download; no inference or tests")
    prefetch.add_argument("--directory", required=True, type=Path)
    record = sub.add_parser("record")
    record.add_argument("file", type=Path, help="JSON exchange with IDs, original and English messages")
    context = sub.add_parser("context")
    context.add_argument("learner_id")
    context.add_argument("query", help="English-normalized query")
    for command in ("interaction", "retry"):
        item = sub.add_parser(command)
        item.add_argument("learner_id")
        item.add_argument("interaction_id")
    worker = sub.add_parser("worker")
    worker.add_argument("--once", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)
    try:
        if args.command == "prefetch-embeddings":
            prefetch_model(args.directory)
            print("Embedding files downloaded and verified. No inference was run.")
        else:
            asyncio.run(execute(args))
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        # Avoid leaking database credentials or interaction text through exception messages.
        print(f"Memory command failed: {type(exc).__name__}", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
