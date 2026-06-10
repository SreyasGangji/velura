# CLAUDE.md — Velura Project Guide

This file tells Claude Code everything it needs to know about the Velura project.
Read this entire file before making any changes.

---

## What is Velura?

Velura is an AI-powered resume tailoring web application. It takes a user's
LaTeX resume and cover letter, a job description, and produces a perfectly
tailored resume + cover letter PDF — optimized for ATS systems, with zero
hallucinations.

**The core problem we solve:** Every other resume tool (Jobscan, Teal, Rezi,
Jobright) either produces generic output, hallucinates experience, stuffs
keywords blindly, or fails to preserve LaTeX formatting. Velura does none of
these things.

---

## Vision & Mission

**Vision:** The smartest, most honest resume tailoring tool available — one
that treats the user's real experience as sacred and never invents anything.

**Mission:** Help job seekers present their genuine experience in the best
possible light for every specific role, without lying, without breaking
formatting, and without noise from irrelevant JD boilerplate.

---

## How We Are Better Than Every Competitor

| Feature | Jobscan | Teal | Rezi | Jobright | Velura |
|---------|---------|------|------|----------|--------|
| LaTeX quality output | ❌ | ❌ | ❌ | ❌ | ✅ |
| Boilerplate JD filter | ❌ | ❌ | ❌ | ❌ | ✅ |
| User edits keyword list | ❌ | ❌ | ❌ | ❌ | ✅ |
| Weighted ATS scoring | partial | ❌ | partial | ❌ | ✅ |
| Before/after diff | ❌ | ❌ | ❌ | ❌ | ✅ |
| Resume + Cover Letter | ❌ | partial | partial | partial | ✅ |
| PDF preview before download | ❌ | ❌ | ❌ | ❌ | ✅ |
| No hallucinations | ❌ | ❌ | ❌ | ❌ | ✅ |
| Free | ❌ | partial | ❌ | partial | ✅ |

---

## Tech Stack

### Frontend
- **Framework:** Next.js 14 (App Router)
- **Language:** TypeScript
- **Styling:** CSS Modules + custom design system (no Tailwind)
- **Auth:** Supabase (Google + GitHub OAuth + Email)
- **Location:** `velura/frontend/`

### Backend
- **Framework:** FastAPI (Python 3.12)
- **AI:** Groq (primary, llama-3.1-70b-versatile) → Gemini Flash (fallback)
- **PDF:** pdflatex + poppler-utils
- **Location:** `velura/backend/`

### Infrastructure
- **Frontend hosting:** Vercel
- **Backend hosting:** Railway (Docker)
- **Database + Auth + Storage:** Supabase (free tier)

---

## Project Structure

```
velura/
├── CLAUDE.md                          ← you are here
├── SETUP.md                           ← deployment guide
├── .env.example                       ← env var template
├── frontend/
│   ├── app/
│   │   ├── page.tsx                   ← redirects / → /login
│   │   ├── layout.tsx                 ← root layout, ThemeProvider
│   │   ├── login/
│   │   │   ├── page.tsx               ← login page (currently hardcoded admin)
│   │   │   └── login.module.css
│   │   ├── dashboard/
│   │   │   ├── layout.tsx             ← sidebar nav layout
│   │   │   ├── page.tsx               ← dashboard home, job history
│   │   │   ├── new/page.tsx           ← new application flow (4 stages)
│   │   │   └── review/[id]/page.tsx   ← 3-panel review screen
│   │   └── auth/callback/route.ts     ← OAuth callback handler
│   ├── lib/
│   │   ├── theme.tsx                  ← dark/light theme provider
│   │   └── supabase.ts                ← Supabase browser client
│   ├── styles/
│   │   └── globals.css                ← full design system, CSS variables
│   ├── tsconfig.json                  ← must have @/* path alias
│   ├── next.config.js                 ← proxies /api/* to backend
│   └── package.json
└── backend/
    ├── main.py                        ← FastAPI entry, loads .env first
    ├── requirements.txt
    ├── Dockerfile                     ← includes TeX Live
    ├── routers/
    │   ├── generate.py                ← main pipeline: tailor→compile→score
    │   ├── jobs.py                    ← list/get jobs + serve PDFs
    │   ├── parse.py                   ← JD keyword extraction
    │   └── recompile.py               ← recompile after user edits
    ├── services/
    │   ├── ai_service.py              ← Groq+Gemini, tailor, score, validate
    │   └── latex_service.py           ← pdflatex compile, page validation
    └── assets/
        ├── base_resume.tex            ← USER'S BASE RESUME (must be placed here)
        └── base_coverletter.tex       ← USER'S BASE COVER LETTER (must be placed here)
```

---

## Current State (what works, what doesn't)

### ✅ Working
- Frontend runs on localhost:3000
- Backend runs on localhost:8000
- Login page renders correctly with dark theme
- Dark/light theme toggle works and persists
- Dashboard layout and sidebar render correctly
- All CSS and design system loads correctly
- **Stage 1 complete (9/9 validation checks pass, ATS score 93, single-page PDF confirmed)**
- **Stage 2 complete:** Cover letter loads metrics from `proof_points.json`; post-generation check verifies ≥2 metrics; retries once if missing
- **Stage 3 complete:** After LaTeX compile, `pdftotext` output is checked for typographic unicode; source is normalized and recompiled if any found
- **Stage 4 complete:** Job Fit Score panel on review page — 4 dimensions (archetype match, seniority alignment, tech stack overlap, experience match) with labeled bars
- **Stage 5 complete:** `_fix_cl_header_duplication` strips duplicate "Dear Hiring Team" / consecutive company name repeats from cover letter body
- `base_resume.tex` and `base_coverletter.tex` placed in `backend/assets/`

### ❌ Not yet working / needs fixing
- **Login:** Currently hardcoded admin login (`admin@velura.dev` / `velura2025`)
  for local testing. Supabase auth not yet connected. Fix: wire up
  `lib/supabase.ts` createClient() to the login form's sign in/sign up calls.
- **Auth guard:** Dashboard is not protected — anyone can access /dashboard
  without logging in. Need middleware to check auth.
- **GitHub OAuth:** Registered in Supabase but OAuth App not yet created
  in GitHub developer settings.
- **Google OAuth:** Not yet set up.
- **Railway deployment:** Not yet deployed.
- **Vercel deployment:** Not yet deployed.

---

## Design System

### Colors
```css
/* Brand — never changes between themes */
--brand:           #30579C   /* primary blue, used on name + section headings in resume */
--highlight:       #5BB8E8   /* cyan accent */

/* Dark theme */
--bg:              #080D1A
--surface:         #0F1729
--card:            #151F35
--border:          #1E2D4A
--text-primary:    #F0F4FF
--text-secondary:  #8BA3C7

/* Light theme */
--bg:              #F4F6FB
--surface:         #FFFFFF
--card:            #FFFFFF
--border:          #DDE3F0
--text-primary:    #0D1626
--text-secondary:  #4A607F
```

### Design Rules
- Dark mode is default
- No Tailwind — use CSS Modules + globals.css variables only
- Cards use `backdrop-filter: blur` + semi-transparent bg (glassmorphism)
- Smooth 200ms transitions on all color changes
- Micro-animations on hover (translateY(-1px) on buttons)
- Skeleton loaders while data loads
- ATS score animates up when it loads
- All spacing uses CSS variables — never hardcode px values in components

### Typography
- Font: Inter (loaded via next/font/google)
- Monospace: JetBrains Mono (for LaTeX editor)
- Scale: 8pt base body → 16pt name in header

---

## The Resume & Cover Letter

The user's resume is a LaTeX file. Key facts about it:
- Font: Helvetica (helvet package) — ATS safe
- Color: `#30579C` on name and section headings
- No FontAwesome icons (removed for ATS compatibility)
- Contact line uses plain `|` separators
- Single page enforced
- Page style: empty (no page numbers)
- `\pdfgentounicode=1` for clean text extraction

**The resume must always stay exactly 1 page.** The backend validates this
after compilation and retightens spacing automatically if it overflows.

---

## AI Rules (CRITICAL — never violate these)

When the AI tailors the resume it must follow these rules absolutely:

1. **NEVER invent** companies, dates, job titles, degrees, or skills
2. **NEVER add** bullet points that didn't exist in the original
3. **ONLY reword** existing bullets to mirror JD keywords naturally
4. **ONLY reorder** bullets within a job (most relevant first)
5. **NEVER change** LaTeX structure, environments, or spacing commands
6. **NEVER add** FontAwesome icons or any special glyph packages
7. Keep all contact info exactly as-is
8. The validation layer in `ai_service.py` checks for hallucinations
   and falls back to the original if validation fails

---

## ATS Scoring Rules

The ATS score is transparent and weighted:
- Required skills match: **55% weight**
- Nice-to-have match: **20% weight**
- Job title match: **15% weight**
- Experience years match: **10% weight**
- Soft skills: **0% weight** (ignored completely)
- Boilerplate (EEO, salary, commute): **filtered out before scoring**

Score labels:
- 80%+ = "Strong match" (green)
- 65-79% = "Good match" (amber)
- <65% = "Needs improvement" (red)

---

## Environment Variables

### Frontend (`frontend/.env.local`)
```
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
GROQ_API_KEY=
GEMINI_API_KEY=
NEXT_PUBLIC_APP_URL=http://localhost:3000
BACKEND_URL=http://localhost:8000
BACKEND_SECRET=velura-local-secret-123
```

### Backend (`backend/.env`)
```
GROQ_API_KEY=
GEMINI_API_KEY=
BACKEND_SECRET=velura-local-secret-123
NEXT_PUBLIC_APP_URL=http://localhost:3000
BASE_RESUME_PATH=./assets/base_resume.tex
BASE_CL_PATH=./assets/base_coverletter.tex
```

---

## Running Locally

### Backend
```bash
cd velura/backend
py -3.12 -m venv venv          # only first time
venv\Scripts\activate           # Windows
pip install -r requirements.txt # only first time
pip install groq --upgrade      # fixes proxies conflict
pip install httpx==0.27.0       # fixes proxies conflict
uvicorn main:app --reload
```
Backend runs on: http://localhost:8000
Health check: http://localhost:8000/health

### Frontend
```bash
cd velura/frontend
npm install                     # only first time
npm run dev
```
Frontend runs on: http://localhost:3000

---

## Immediate Next Tasks (priority order)

1. **Fix login** — replace hardcoded auth with real Supabase email auth
2. **Add auth middleware** — protect /dashboard routes
3. **Test generate flow** — paste a real Google JD and verify end-to-end
   (Stage 1–5 all running, ATS 93+, Job Fit Score visible, no CL header duplication)
4. **Set up GitHub OAuth** — create OAuth App at github.com/settings/developers
5. **Deploy backend** to Railway
6. **Deploy frontend** to Vercel
7. **Set up Google OAuth** — Google Cloud Console

---

## What NOT to Do

- Do NOT use Tailwind — we use CSS Modules only
- Do NOT change the resume LaTeX structure
- Do NOT add FontAwesome or any icon fonts to the resume
- Do NOT change the color `#30579C` — it's the brand color
- Do NOT use `npm audit fix --force` — it breaks Next.js version
- Do NOT upgrade Next.js to 16 — breaking changes
- Do NOT store sensitive keys in code — use .env files only
- Do NOT commit .env.local or .env to git

---

## Deployment Checklist (when ready)

- [ ] Backend assets folder has base_resume.tex and base_coverletter.tex
- [ ] All env vars filled in
- [ ] GitHub OAuth App created and configured in Supabase
- [ ] Google OAuth credentials created and configured in Supabase
- [ ] Backend pushed to GitHub → deployed on Railway
- [ ] BACKEND_URL updated in frontend .env.local
- [ ] Frontend pushed to GitHub → deployed on Vercel
- [ ] NEXT_PUBLIC_APP_URL updated to Vercel URL
- [ ] Supabase OAuth redirect URLs updated to production URLs
- [ ] Supabase email confirmation turned back ON for production

---

## Contact / Owner

**Project:** Velura
**Owner:** Sreyas Gangji
**Email:** sreyasgangji@gmail.com
**Resume color:** #30579C
**Stack:** Next.js + FastAPI + Supabase + Groq + Railway + Vercel
