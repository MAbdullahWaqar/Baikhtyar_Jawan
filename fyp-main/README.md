This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app), plus a Flask backend for auth, RAG, the pedagogical tutor, and the resource agent.

## Getting Started

You need **three processes**: Ollama, Flask, and Next.js.

### 1. Ollama (local models)

Pull and leave `ollama serve` (or the Ollama app) running:

```bash
ollama pull gemma4:e2b
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama serve
```

- **Tutor / lesson + diagnostic Q&A:** `gemma4:e2b` (set `LOCAL_MODEL_NAME` in `backend/.env`)
- **Resource agent (videos / articles / free references):** `qwen3:4b-instruct-2507-q4_K_M` (set in `backend/resource_agent/config/config.yaml`)

### 2. Flask backend (API, port 5000)

Copy `backend/.env.example` to `backend/.env` and fill in secrets. Never commit `backend/.env`.

Required for local tutor + resources: `MONGODB_URI`, `CORS_ORIGIN`, `TAVILY_API_KEY`, `LOCAL_MODEL_NAME=gemma4:e2b`.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate          # macOS / Linux
# .venv\Scripts\activate           # Windows
pip install -r requirements.txt
python app.py
```

The API serves routes under `/api/...`. Pedagogical demo endpoints:

- `POST /api/pedagogical/lesson-plan`
- `POST /api/pedagogical/explain`
- `GET /api/pedagogical/status`

### 3. Next.js frontend (port 3000)

```bash
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). Tutor demo: [http://localhost:3000/pedagogical-demo](http://localhost:3000/pedagogical-demo).

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Environment variables (frontend)

API calls use **`lib/backendUrl.ts`**: `NEXT_PUBLIC_API_URL` when set (production), otherwise **`http://localhost:5000`** for local Flask.

For **production** (Vercel + Render), set **`NEXT_PUBLIC_API_URL`** to your backend origin (no trailing slash) and follow **`PRODUCTION-DEPLOY-NOTES.txt`** for CORS and the full checklist.

Locally you can omit `NEXT_PUBLIC_API_URL`.

## Flask backend (API)

The backend is a standalone Flask service (MongoDB auth, CORS, pedagogical LangGraph tutor, Tavily resource agent).

See `backend/.env.example` for the full key list. The Next.js app resolves the base URL via `getBackendBaseUrl()` / `backendUrl()` in `lib/backendUrl.ts`.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
