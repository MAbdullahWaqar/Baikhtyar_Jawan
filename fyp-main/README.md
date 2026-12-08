# Frontend and backend

Next.js frontend plus Flask accounts, courses, RAG, tutoring and resources.
All generative inference now uses the shared **llama.cpp** server.

For setup/run, follow [the root quick-start](../README.md). From repository root:

```sh
python3 scripts/local.py --download-models
# Once this download-only command finishes:
python3 scripts/local.py
```

Sparky uses the pedagogical graph, local curriculum and learner memory. Its
completed exchanges feed the separate memory worker. The
[memory integration guide](../docs/MEMORY_INTEGRATION.md) describes the contract.

For manual startup, install `backend/requirements.txt` and `../services/learner_memory`
and configure `backend/.env` from its example. Start MongoDB, PostgreSQL with
pgvector, and llama.cpp b11429 on loopback port 8081 with one slot and the
`learner-backbone` alias. Supply verified CPU MiniLM files via
`BJ_MEMORY_EMBEDDING_CACHE`. Run `python inference_gateway.py` and `python app.py`
from `backend/`. Export the same memory settings for `bj-memory init-db` and
`bj-memory worker`. Run `npm ci` and `npm run dev` here.
`NEXT_PUBLIC_API_URL` selects the frontend API origin, defaulting to
`http://localhost:5000`.

`POST /api/login` returns a signed learner session. Use it as the bearer token
for Sparky, saved lessons, quiz submission, and language settings.
`POST /api/sparky/chat` accepts `message`, `dateKey`, and a stable `turnId`.
When a reply is awaiting translation, `POST /api/sparky/chat/<turnId>/localize`
retries localization using the saved English answer.

From `backend/`, run `python -m unittest discover -s tests` to check the tutor
graph and inference queue with faked dependencies.

`PRODUCTION-DEPLOY-NOTES.txt` is historical. Current hosted deployment also
needs access to a compatible llama.cpp server with appropriate capacity/security;
old hosted-provider assumptions no longer apply.
