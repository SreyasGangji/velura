# Velura

**AI-powered resume tailoring that preserves your formatting and never hallucinates your experience.**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-14-black?style=flat-square&logo=next.js)](https://nextjs.org)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python)](https://python.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=flat-square&logo=typescript)](https://typescriptlang.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)](LICENSE)

---

Velura takes your LaTeX resume and a job description, runs a holistic career-ops evaluation against your full work history, and produces a tailored resume + cover letter PDF — single page, ATS-clean, zero hallucinations.

Every competitor either generates boilerplate output, stuffs keywords blindly, invents credentials you don't have, or breaks your LaTeX formatting. Velura does none of these things. The AI only rewords and reorders what already exists; it cannot add jobs, degrees, or skills that aren't in your profile.

| Feature | Jobscan | Teal | Rezi | Jobright | **Velura** |
|---------|:-------:|:----:|:----:|:--------:|:----------:|
| LaTeX quality output | ❌ | ❌ | ❌ | ❌ | ✅ |
| Boilerplate JD filter | ❌ | ❌ | ❌ | ❌ | ✅ |
| User-editable keyword list | ❌ | ❌ | ❌ | ❌ | ✅ |
| Weighted ATS scoring | partial | ❌ | partial | ❌ | ✅ |
| Before/after diff | ❌ | ❌ | ❌ | ❌ | ✅ |
| Resume + cover letter | ❌ | partial | partial | partial | ✅ |
| PDF preview before download | ❌ | ❌ | ❌ | ❌ | ✅ |
| No hallucinations | ❌ | ❌ | ❌ | ❌ | ✅ |
| Free | ❌ | partial | ❌ | partial | ✅ |

---

## Features

**Career-ops tailoring** — The AI doesn't just match keywords. It reads your full `cv.md` (career narrative), `profile.json` (target roles, strengths, narrative), and `proof_points.json` (verified metrics). It produces a 6-block evaluation — fit score, CV match items, gap analysis, archetype classification, personalization hooks, and keyword prioritization — before it rewrites a single bullet.

**Structural injection, not search-and-replace** — Tailored content is injected directly into the LaTeX AST (section by section, bullet by bullet). The LaTeX structure, spacing commands, and formatting are never touched.

**Local keyword extraction** — Job description parsing uses a curated skills database and regex matching. Zero AI tokens consumed before the tailoring step.

**Multi-provider AI rotation** — Groq (llama-3.1-70b) → Gemini Flash → NVIDIA NIM. If one provider hits a rate limit or fails mid-request, the next one takes over transparently. No errors surface to the user.

**Single-page enforcement** — After compilation, `pdflatex` output is validated for page count. If the resume overflows, spacing parameters are tightened automatically and recompiled before returning.

**ATS scoring with breakdown** — Required skills (55%), nice-to-have (20%), title match (15%), experience years (10%). Boilerplate EEO/salary language is filtered before scoring. Score is labeled: Strong match / Good match / Needs improvement.

**Job Fit Score** — 4-dimension radar: archetype match, seniority alignment, tech stack overlap, experience relevance. Displayed as labeled progress bars on the review screen.

**Supabase auth** — Google OAuth, GitHub OAuth, and email/password. Auth middleware protects all dashboard routes. JWT validation on every backend request.

**Onboarding flow** — Users upload any resume format; the parser extracts structure and stores it. No LaTeX knowledge required to use the app.

**Analytics dashboard** — Application history, ATS score trends, and keyword coverage over time.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14 (App Router), TypeScript, CSS Modules |
| Backend | FastAPI, Python 3.12, uvicorn |
| AI | Groq (llama-3.1-70b-versatile) → Gemini Flash → NVIDIA NIM |
| PDF | pdflatex (MiKTeX on Windows, TeX Live on Linux/Docker) |
| Text extraction | pdftotext (poppler-utils) |
| Database / Auth / Storage | Supabase (PostgreSQL + GoTrue + S3-compatible storage) |
| Frontend hosting | Vercel |
| Backend hosting | Railway (Docker) |

---

## Getting Started

### Prerequisites

- **Python 3.12** (not 3.13/3.14 — pydantic-core wheels are only built for 3.12)
- **Node.js 18+**
- **MiKTeX** (Windows) or **TeX Live** (Linux/macOS) with `pdflatex` and `pdftotext` in PATH
  - Windows: [miktex.org/download](https://miktex.org/download) — install for all users, add to PATH
  - Ubuntu/Debian: `sudo apt-get install texlive-full poppler-utils`
- A [Supabase](https://supabase.com) project (free tier works)
- At least one [Groq API key](https://console.groq.com) (free)

### Clone and install

```bash
git clone https://github.com/your-username/velura.git
cd velura
```

**Backend:**

```bash
cd backend
py -3.12 -m venv venv          # Windows
# python3.12 -m venv venv      # macOS/Linux
venv\Scripts\activate           # Windows
# source venv/bin/activate      # macOS/Linux
pip install -r requirements.txt
```

**Frontend:**

```bash
cd frontend
npm install
```

### Environment variables

Copy the example files and fill in your keys:

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

See the comments in each `.env.example` for where to get each value. The minimum required keys to run locally:

| File | Key | Where to get it |
|------|-----|----------------|
| `backend/.env` | `GROQ_API_KEY` | [console.groq.com](https://console.groq.com) |
| `backend/.env` | `BACKEND_SECRET` | any random string |
| `frontend/.env.local` | `NEXT_PUBLIC_SUPABASE_URL` | Supabase → Settings → API |
| `frontend/.env.local` | `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Supabase → Settings → API |
| `frontend/.env.local` | `BACKEND_SECRET` | same value as backend |

### Add your resume and cover letter

Place your base LaTeX files in `backend/assets/`:

```
backend/assets/base_resume.tex       ← your resume template
backend/assets/base_coverletter.tex  ← your cover letter template
```

Fill in `backend/assets/cv.md`, `backend/assets/profile.json`, and `backend/assets/proof_points.json` with your real career data (see the placeholder files for the expected structure).

### Run locally

**Backend** (terminal 1):

```bash
cd backend
venv\Scripts\activate           # Windows
# source venv/bin/activate      # macOS/Linux
uvicorn main:app --reload
# → http://localhost:8000
# → http://localhost:8000/health
```

**Frontend** (terminal 2):

```bash
cd frontend
npm run dev
# → http://localhost:3000
```

### Deploy

**Backend → Railway:**

1. Push the repo to GitHub
2. New project on [railway.app](https://railway.app) → Deploy from GitHub repo → select `backend/`
3. Railway auto-detects the `Dockerfile` — it includes TeX Live, so pdflatex is pre-installed
4. Add all `backend/.env` variables in Railway's environment settings
5. Copy the generated Railway URL and set it as `BACKEND_URL` in your frontend environment

**Frontend → Vercel:**

1. New project on [vercel.com](https://vercel.com) → Import from GitHub → select `frontend/`
2. Add all `frontend/.env.local` variables in Vercel's environment settings
3. Update `NEXT_PUBLIC_APP_URL` to your Vercel URL
4. Update `BACKEND_URL` to your Railway URL
5. Update Supabase OAuth redirect URLs (see maintenance notes below)

---

## Maintenance Notes

These are operational details that will cost you time if you don't know them upfront.

### Supabase free tier — project pausing

Supabase pauses projects with no activity for 7 days on the free tier. When paused, all auth and database calls fail silently.

- **Option 1 (recommended for production):** Upgrade to Pro ($25/month) — projects never pause
- **Option 2 (free):** Set up [UptimeRobot](https://uptimerobot.com) to ping your Supabase project URL (`https://<project-ref>.supabase.co`) every 5 days
- **Option 3:** Log in to the Supabase dashboard weekly; if paused, click **Restore project**

To restore a paused project: [supabase.com/dashboard](https://supabase.com/dashboard) → your project → **Restore project** button.

### Railway free tier — cold starts

Railway free tier apps sleep after inactivity. The first request after sleep takes 10–30 seconds (users see a loading spinner).

- **To prevent:** Upgrade to Hobby plan ($5/month), or use UptimeRobot to ping `https://your-backend.up.railway.app/health` every 5 minutes
- The `/health` endpoint returns `{"status":"ok"}` and costs nothing to serve

### Groq API — daily token limits

Free tier: 100,000 tokens/day per API key. The app automatically rotates to Gemini Flash and NVIDIA NIM when the limit is hit — no action needed from users.

To raise the effective limit: create additional free Groq accounts and add their keys as `GROQ_API_KEY_2`, `GROQ_API_KEY_3`, etc. in the backend environment. The rotation logic picks them up automatically.

### MiKTeX — first compile on a new machine

The first time `pdflatex` runs on a fresh MiKTeX install, it auto-downloads missing packages (helvet, paracol, titlesec, etc.). This can take 2–3 minutes and the request will time out if it happens mid-pipeline.

**Fix:** Run a dummy compile once before starting the backend:

```bash
echo "\documentclass{article}\begin{document}Hello\end{document}" > C:/velura_temp/test.tex
pdflatex -output-directory C:/velura_temp C:/velura_temp/test.tex
```

On Railway/Docker, TeX Live is pre-installed in the `Dockerfile` with all required packages, so this doesn't apply.

### OAuth redirect URLs — new domain checklist

When you deploy to a new domain (or change your Vercel URL), update the OAuth callback URL in **three places**:

1. **Supabase Dashboard** → Auth → URL Configuration → add `https://your-domain.com/auth/callback`
2. **Google Cloud Console** → APIs & Services → Credentials → your OAuth client → Authorized redirect URIs
3. **GitHub Developer Settings** → OAuth Apps → your app → Authorization callback URL

All three must point to exactly `https://your-domain.com/auth/callback`. A mismatch causes a silent redirect failure after OAuth login.

### Environment variables — deployment checklist

When moving to a new environment, these four variables always need updating:

| Variable | Update to |
|----------|-----------|
| `NEXT_PUBLIC_APP_URL` | Your actual frontend domain |
| `BACKEND_URL` | Your Railway backend URL |
| `SUPABASE_JWT_SECRET` | Supabase → Settings → API → JWT Settings |
| OAuth redirect URLs | In all 3 places above |

### Windows local development

```bash
# Start backend
cd backend && venv\Scripts\activate && uvicorn main:app --reload

# If port 8000 is already in use:
Get-Process python | Stop-Process -Force

# Python version check (must be 3.12, not 3.13/3.14):
py --version

# Verify pdflatex is in PATH:
pdflatex --version
```

---

## Project Structure

```
velura/
├── .gitignore
├── .env.example                         ← combined env reference
├── CLAUDE.md                            ← AI coding instructions (checked in)
├── README.md
│
├── frontend/                            ← Next.js 14 app (deployed to Vercel)
│   ├── app/
│   │   ├── page.tsx                     ← redirects / → /login
│   │   ├── layout.tsx                   ← root layout, ThemeProvider
│   │   ├── login/page.tsx               ← Supabase email + OAuth login
│   │   ├── auth/callback/route.ts       ← OAuth callback handler
│   │   └── dashboard/
│   │       ├── layout.tsx               ← sidebar nav
│   │       ├── page.tsx                 ← home / job history
│   │       ├── new/page.tsx             ← new application flow (4 stages)
│   │       ├── review/[id]/page.tsx     ← 3-panel review (PDF / LaTeX / ATS)
│   │       ├── analytics/page.tsx       ← score trends and keyword coverage
│   │       ├── history/page.tsx         ← full application history
│   │       ├── onboarding/page.tsx      ← first-run resume upload
│   │       └── resumes/page.tsx         ← saved resume versions
│   ├── components/ui/                   ← shared UI components
│   ├── lib/
│   │   ├── supabase.ts                  ← Supabase browser client
│   │   └── theme.tsx                    ← dark/light theme provider
│   ├── styles/globals.css               ← design system (CSS variables)
│   ├── .env.example
│   └── next.config.js                   ← proxies /api/* → backend
│
└── backend/                             ← FastAPI app (deployed to Railway)
    ├── main.py                          ← app entry, router registration
    ├── Dockerfile                       ← includes TeX Live + poppler
    ├── requirements.txt
    ├── .env.example
    ├── assets/
    │   ├── base_resume.tex              ← your resume template (fill in your data)
    │   ├── base_coverletter.tex         ← your cover letter template
    │   ├── cv.md                        ← career narrative for AI context
    │   ├── profile.json                 ← target roles, strengths, narrative
    │   └── proof_points.json            ← verified metrics (never hallucinated)
    ├── routers/
    │   ├── generate.py                  ← main pipeline: tailor → compile → score
    │   ├── jobs.py                      ← list/get jobs, serve PDFs
    │   ├── parse.py                     ← JD keyword extraction (no AI tokens)
    │   ├── recompile.py                 ← recompile after user edits
    │   ├── resumes.py                   ← resume upload and management
    │   └── onboarding.py                ← user onboarding flow
    ├── services/
    │   ├── ai_service.py                ← multi-provider AI, tailoring, scoring
    │   ├── latex_service.py             ← pdflatex compile, page validation
    │   ├── resume_parser.py             ← LaTeX AST parse + structural injection
    │   ├── user_service.py              ← user profile loading (Supabase / local)
    │   ├── auth_service.py              ← JWT validation
    │   └── skills_db.py                 ← local keyword extraction database
    └── utils/
        └── latex_helpers.py             ← LaTeX ↔ plain text conversion utilities
```

---

## License

MIT — see [LICENSE](LICENSE) for details.
