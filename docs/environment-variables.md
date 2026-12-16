# Environment variables

Secrets must never be committed. Use `.env` locally (gitignored) and host secret stores in cloud (Render / Vercel).

Templates: [`.env.example`](../.env.example) · [`backend/.env.example`](../backend/.env.example) · [`frontend/.env.example`](../frontend/.env.example)

---

## Frontend (Vercel / Vite)

| Variable | Required | Secret? | Description |
| --- | --- | --- | --- |
| `VITE_API_BASE_URL` | Yes | No | Render API origin, HTTPS, no trailing slash |
| `VITE_SUPABASE_URL` | Yes | No | Supabase project URL |
| `VITE_SUPABASE_ANON_KEY` | Yes | Public | Supabase **anon** key only |

Vite inlines `VITE_*` at **build** time — set them in Vercel before building. After changing them, redeploy.

**Forbidden on Vercel:** `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `OPENAI_API_KEY`, `GROQ_API_KEY`.

---

## Backend (Render / local FastAPI)

| Variable | Required | Secret? | Description |
| --- | --- | --- | --- |
| `APP_NAME` | No | No | API display name |
| `APP_ENV` | Yes (prod) | No | `production` in cloud; `development` locally |
| `API_PREFIX` | No | No | Default `/api` |
| `LOG_LEVEL` | No | No | Default `INFO` |
| `EXPOSE_API_DOCS` | No | No | `true` to enable `/docs` in production (default off) |
| `CORS_ORIGINS` | Yes (prod) | No | Comma-separated exact HTTPS origins (Vercel). Loopback origins are stripped in production |
| `SUPABASE_URL` | Yes | No | Same project URL as frontend |
| `SUPABASE_SERVICE_ROLE_KEY` | Yes | **Yes** | Server-only |
| `SUPABASE_JWT_SECRET` | Recommended | **Yes** | HS256 fallback; ES256 uses JWKS via `SUPABASE_URL` |
| `GROQ_API_KEY` | Recommended | **Yes** | Copilot + report commentary |
| `GROQ_CHAT_MODEL` | No | No | Default `openai/gpt-oss-20b` |
| `OPENAI_API_KEY` | Recommended (RAG) | **Yes** | Live embeddings / indexing |
| `OPENAI_CHAT_MODEL` | No | No | Chat fallback if Groq unset |
| `OPENAI_EMBEDDING_MODEL` | No | No | Default `text-embedding-3-small` (1536-d) |
| `MAX_UPLOAD_BYTES` | No | No | Default `20971520` |

### Production CORS rules (code)

- `APP_ENV=production` → **no** localhost CORS regex.
- Loopback origins in `CORS_ORIGINS` are ignored in production.
- Empty `CORS_ORIGINS` in production → browsers blocked; `/api/health/ready` returns **503** with `cors_origins_empty`.

---

## Local development quick start

```bash
cp frontend/.env.example frontend/.env
cp backend/.env.example backend/.env
# Fill real values; leave APP_ENV=development on backend
```

Canonical ports: frontend `5173`, backend `8000` (see `scripts/start-local.ps1`).
