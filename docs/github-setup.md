# GitHub setup (manual)

This repo is prepared for GitHub. **Do not** push secrets. Local `.env` files are gitignored.

## Before first push

1. Confirm `git status` does **not** list `backend/.env`, `frontend/.env`, or `.venv` / `node_modules` / `dist`.
2. Confirm only `.env.example` files are tracked for env templates.
3. Rotate any keys that were ever pasted into chat (Groq, etc.).

## Create a GitHub repository and push

Requires [Git](https://git-scm.com/) and either [GitHub CLI](https://cli.github.com/) (`gh`) or the GitHub website.

### Option A — GitHub CLI (recommended)

From the project root (after the local initial commit exists):

```bash
# Sign in once (browser)
gh auth login

# Create a private repo under your account and set origin
gh repo create my-pmo-workspace --private --source=. --remote=origin

# Push main
git push -u origin HEAD
```

Use `--public` only if you intentionally want a public repo (still never commit secrets).

### Option B — Website + git remote

1. On GitHub: **New repository** → create empty repo (no README/license if you already committed locally).
2. Then:

```bash
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/YOUR_REPO_NAME.git
git branch -M main
git push -u origin main
```

SSH alternative:

```bash
git remote add origin git@github.com:YOUR_GITHUB_USERNAME/YOUR_REPO_NAME.git
git push -u origin main
```

## After push

- Connect **Render** and **Vercel** to this GitHub repo (see [`deployment-plan.md`](./deployment-plan.md)).
- Store production secrets only in host dashboards, not in git.
