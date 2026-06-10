# Velura — Setup Guide

## Prerequisites
- Node.js 18+ 
- Python 3.11+
- Docker (for local LaTeX compilation)
- Git

## Accounts you need (all free)
| Service | Purpose | URL |
|---------|---------|-----|
| Supabase | Auth + DB + Storage | supabase.com |
| Railway | Backend + LaTeX | railway.app |
| Vercel | Frontend hosting | vercel.com |
| Groq | Primary AI API | console.groq.com |
| Google AI Studio | Fallback AI API | aistudio.google.com |

## Step 1 — Clone and install
```bash
git clone https://github.com/yourusername/velura.git
cd velura
cp .env.example .env.local
# Fill in .env.local with your keys (see .env.example for instructions)
```

## Step 2 — Frontend setup
```bash
cd frontend
npm install
npm run dev   # runs on http://localhost:3000
```

## Step 3 — Backend setup
```bash
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload  # runs on http://localhost:8000
```

## Step 4 — Deploy
- **Frontend**: Push to GitHub → import in vercel.com → add env vars
- **Backend**: Push to GitHub → import in railway.app → add env vars → deploys with Dockerfile

## Project Structure
```
velura/
├── frontend/          # Next.js app
│   ├── app/           # App router pages
│   ├── components/    # UI components
│   ├── lib/           # Supabase client, utils
│   └── styles/        # Global CSS + theme
├── backend/           # FastAPI app
│   ├── main.py        # Entry point
│   ├── routers/       # API routes
│   ├── services/      # AI, LaTeX, ATS logic
│   └── Dockerfile     # Includes TeX Live
├── .env.example       # ← fill this in
└── SETUP.md           # This file
```
