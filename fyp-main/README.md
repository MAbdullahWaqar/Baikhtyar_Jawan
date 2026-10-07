# Frontend and prototype backend

Next.js frontend plus Flask accounts, courses, RAG, tutoring and resources.
All generative inference now uses the shared **llama.cpp** server.

For setup/run, follow [the root quick-start](../README.md). From repository root:

```sh
python3 scripts/local.py --download-models
# Once this download-only command finishes:
python3 scripts/local.py
```

Read [the teammate memory guide](../docs/MEMORY_INTEGRATION.md) to wire completed
exchanges and context retrieval. The launcher runs a memory worker, but does not
automatically connect the prototype routes to it.

Manual startup: install `backend/requirements.txt` and `../services/learner_memory`,
configure `backend/.env` from its example, start MongoDB and llama.cpp b11429,
and supply verified CPU MiniLM files via `BJ_MEMORY_EMBEDDING_CACHE`. Run
`python app.py` from `backend/`. Run `npm ci` and `npm run dev` here.
`NEXT_PUBLIC_API_URL` selects the frontend API origin, defaulting to
`http://localhost:5000`.

Endpoints: `GET /api/health`, `GET /api/pedagogical/status`,
`POST /api/pedagogical/lesson-plan`, `POST /api/pedagogical/explain`,
`POST /api/quiz/judge`. Pedagogical status exposes `inference_engine` and
`inference_url` instead of `ollama_url`. Provider-neutral modules are
`local_inference` and `llm_service`. Existing task prompts are preserved;
existing deterministic fallbacks remain where present.

`PRODUCTION-DEPLOY-NOTES.txt` is historical. Current hosted deployment also
needs access to a compatible llama.cpp server with appropriate capacity/security;
old hosted-provider assumptions no longer apply.
