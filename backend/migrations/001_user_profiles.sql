-- Run this in Supabase SQL Editor (Dashboard > SQL Editor > New Query)

-- Career-ops user profiles: cv_md, profile_json, proof_points per user
create table if not exists user_profiles (
  user_id       uuid references auth.users(id) on delete cascade primary key,
  cv_md         text,
  profile_json  jsonb,
  proof_points  jsonb,
  updated_at    timestamptz default now()
);

alter table user_profiles enable row level security;

create policy "Users own their profile"
  on user_profiles for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

-- Jobs table — replaces in-memory job_store
create table if not exists jobs (
  id                    uuid primary key default gen_random_uuid(),
  user_id               uuid references auth.users(id) on delete cascade not null,
  company               text not null,
  job_title             text not null,
  created_at            timestamptz default now(),
  ats_score             integer,
  status                text default 'tailored',
  resume_tex            text,
  coverletter_tex       text,
  resume_pdf_path       text,
  coverletter_pdf_path  text,
  ats_data              jsonb,
  job_fit               jsonb,
  tailored_json         jsonb,
  evaluation            jsonb,
  keywords_required     text[],
  keywords_nice_to_have text[],
  cl_warning            text
);

alter table jobs enable row level security;

create policy "Users own their jobs"
  on jobs for all
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

create index if not exists jobs_user_id_created_at on jobs (user_id, created_at desc);
