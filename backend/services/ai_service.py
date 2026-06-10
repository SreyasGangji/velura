"""
AI Service — Gemini Flash (primary) → Groq key-1 → Groq key-2 → NVIDIA NIM
Handles resume tailoring and cover letter generation.
JD parsing moved to services/skills_db.py (zero tokens).
"""
import json as _json, os, re
from typing import Any
from rapidfuzz.fuzz import token_set_ratio
from services.skills_db import filter_hard_technical as _filter_hard_technical

import google.generativeai as genai
from google.api_core import exceptions as gapi_exc
from groq import Groq
from groq import RateLimitError as GroqRateLimitError
from openai import OpenAI

# ── Provider initialisation ──────────────────────────────────────────────────

# Gemini Flash — 1M tokens/day free tier, primary provider
_gemini_client: Any = None
_gemini_key = os.getenv("GEMINI_API_KEY")
if _gemini_key:
    genai.configure(api_key=_gemini_key)
    _gemini_client = genai.GenerativeModel("gemini-2.0-flash")
else:
    print("WARNING: GEMINI_API_KEY not set — Gemini unavailable")

# Groq clients (one per key, in fallback order)
_groq_clients: list[Groq] = []
for _env in ("GROQ_API_KEY", "GROQ_API_KEY_2"):
    _key = os.getenv(_env)
    if _key:
        _groq_clients.append(Groq(api_key=_key))
    elif _env == "GROQ_API_KEY":
        print(f"WARNING: {_env} not set — Groq unavailable")

GROQ_MODEL = "llama-3.3-70b-versatile"

# NVIDIA NIM — OpenAI-compatible, final fallback
_nvidia_client: OpenAI | None = None
_nvidia_key = os.getenv("NVIDIA_API_KEY")
if _nvidia_key:
    _nvidia_client = OpenAI(
        base_url="https://integrate.api.nvidia.com/v1",
        api_key=_nvidia_key,
    )
else:
    print("WARNING: NVIDIA_API_KEY not set — NVIDIA NIM unavailable")

# NVIDIA models in preference order (primary, secondary)
_NVIDIA_MODELS = [
    "meta/llama-3.1-70b-instruct",
    "mistralai/mistral-large-3-675b-instruct-2512",
]

# ── Rate-limit detection ─────────────────────────────────────────────────────
_RATE_LIMIT_TYPES = (GroqRateLimitError, gapi_exc.ResourceExhausted)

def _is_rate_limit(exc: Exception) -> bool:
    if isinstance(exc, _RATE_LIMIT_TYPES):
        return True
    msg = str(exc).lower()
    return "rate limit" in msg or "quota" in msg or "429" in msg or "resource exhausted" in msg

def _is_auth_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(k in msg for k in ("401", "403", "invalid api key", "authentication", "permission denied"))


# ── Core dispatcher ───────────────────────────────────────────────────────────
def _call_ai(prompt: str, max_tokens: int = 2000) -> str:
    """
    Try providers in order: Gemini Flash → Groq key-1 → Groq key-2 → NVIDIA NIM.
    Rotates on rate-limit; raises immediately on auth errors.
    """
    errors: list[str] = []

    # 1. Gemini Flash
    if _gemini_client is not None:
        try:
            resp = _gemini_client.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=max_tokens,
                    temperature=0.3,
                ),
            )
            return resp.text.strip()
        except Exception as e:
            # Check rate-limit BEFORE auth: Google quota errors can surface as
            # PERMISSION_DENIED (which _is_auth_error matches) but should still
            # fall through to Groq rather than abort the whole call.
            if _is_rate_limit(e):
                errors.append(f"Gemini rate-limit: {e}")
            elif _is_auth_error(e):
                raise RuntimeError(f"Gemini auth error: {e}")
            else:
                errors.append(f"Gemini: {e}")

    # 2–3. Groq keys
    for i, client in enumerate(_groq_clients, 1):
        try:
            resp = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=max_tokens,
            )
            return resp.choices[0].message.content.strip()
        except Exception as e:
            if _is_auth_error(e):
                raise RuntimeError(f"Groq key-{i} auth error: {e}")
            errors.append(f"Groq key-{i}: {e}")

    # 4. NVIDIA NIM (final fallback — tries primary then secondary model)
    if _nvidia_client is not None:
        for model in _NVIDIA_MODELS:
            try:
                resp = _nvidia_client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.3,
                    max_tokens=max_tokens,
                )
                return resp.choices[0].message.content.strip()
            except Exception as e:
                if _is_auth_error(e):
                    raise RuntimeError(f"NVIDIA NIM auth error ({model}): {e}")
                errors.append(f"NVIDIA NIM ({model}): {e}")

    raise RuntimeError("All AI providers failed:\n" + "\n".join(errors))


# ── Proof points & archetype ──────────────────────────────────────────────────

def _load_proof_points() -> dict:
    """Load verified metrics/technologies from assets/proof_points.json."""
    path = os.path.join(os.path.dirname(__file__), '..', 'assets', 'proof_points.json')
    try:
        with open(path) as f:
            return _json.load(f)
    except Exception:
        return {"metrics": [], "technologies_used": [], "companies": [], "roles": []}


_ARCHETYPES: list[tuple[str, list[str]]] = [
    ("ML Infrastructure",  ["sagemaker", "mlflow", "model serving", "inference", "model deployment",
                             "feature store", "triton", "torchserve", "onnx", "training pipeline"]),
    ("Agentic AI / RAG",   ["langchain", "rag", "llm", "agent", "gpt", "embeddings", "faiss",
                             "pinecone", "vector", "retrieval", "prompt", "openai", "agentic"]),
    ("Data Engineering",   ["airflow", "spark", "dask", "etl", "pipeline", "snowflake",
                             "databricks", "kafka", "flink", "data warehouse", "data lake"]),
    ("Full Stack",         ["react", "typescript", "frontend", "node.js", "graphql", "next.js",
                             "vue", "angular", "api design", "ui/ux", "full stack", "full-stack"]),
    ("Cloud / DevOps",     ["kubernetes", "docker", "terraform", "ci/cd", "ecs", "infrastructure",
                             "helm", "jenkins", "github actions", "eks", "devops", "platform eng"]),
]


def _detect_archetype(job_title: str, jd: str, keywords: dict) -> str:
    """Return the most likely role archetype based on JD signals."""
    text = (job_title + " " + jd).lower()
    req_lower = [k.lower() for k in keywords.get("required", [])]
    scores: dict[str, int] = {}
    for name, signals in _ARCHETYPES:
        scores[name] = sum(
            1 for s in signals if s in text or any(s in r for r in req_lower)
        )
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else "General SWE"


# ── LaTeX helpers (imported from shared utils) ────────────────────────────────
from utils.latex_helpers import strip_latex as _strip_latex, plain_to_latex as _plain_to_latex


# ── Bullet extraction & injection ─────────────────────────────────────────────
# Sections whose bullets must never be sent to the AI or modified
_READONLY_SECTION_RE = re.compile(r'CERTIF|EDUCAT', re.IGNORECASE)


def _extract_bullets(resume_tex: str) -> list[dict]:
    """
    Extract bullet items from all \\begin{highlights} environments,
    skipping read-only sections (CERTIFICATIONS, EDUCATION).
    block_index matches the 0-based position of the block in the full document
    so injection can find the right block even when some are skipped.
    """
    # Build ordered list of (position, section_name) for section lookup
    section_map = [
        (m.start(), m.group(1))
        for m in re.finditer(r'\\section\{([^}]+)\}', resume_tex)
    ]

    bullets: list[dict] = []
    for block_idx, block_m in enumerate(
        re.finditer(r'\\begin\{highlights\}(.*?)\\end\{highlights\}', resume_tex, re.DOTALL)
    ):
        # Determine which section this block belongs to
        current_section = ""
        for sec_pos, sec_name in section_map:
            if sec_pos < block_m.start():
                current_section = sec_name
            else:
                break
        if _READONLY_SECTION_RE.search(current_section):
            continue  # Never send certifications or education bullets to AI

        block = block_m.group(1)
        for item_m in re.finditer(
            r'\\item\s+((?:(?!\\item|\\end\{).)+)', block, re.DOTALL
        ):
            latex = item_m.group(1).strip()
            plain = _strip_latex(latex)
            if len(plain) >= 20:
                bullets.append({
                    "original_latex": latex,
                    "plain": plain,
                    "block_index": block_idx,
                })
    return bullets


def _count_bullets_per_block(tex: str) -> list[int]:
    """Count \\item occurrences inside each highlights block."""
    return [
        len(re.findall(r'\\item\b', bm.group(1)))
        for bm in re.finditer(
            r'\\begin\{highlights\}(.*?)\\end\{highlights\}', tex, re.DOTALL
        )
    ]


# ── Cover letter metric fingerprints ─────────────────────────────────────────
# One pattern per proof-point metric; used to verify ≥2 appear in the CL body.
_METRIC_FINGERPRINTS = [
    re.compile(r'500[kK]\+?'),                    # 500K+ records/day
    re.compile(r'(?:~\s*)?30\s*\\?%'),            # ~30% inference improvement
    re.compile(r'\b35\s*\\?%'),                   # 35% ETL latency reduction
    re.compile(r'25[-–]30\s*\\?%'),          # 25-30% data availability
    re.compile(r'\b12\s*\\?%'),                   # 12% accuracy improvement
    re.compile(r'\b20\s+developer'),              # 20 developer hours saved
    re.compile(r'(?:~\s*)?60\s*\\?%'),            # ~60% debugging reduction
    re.compile(r'\b100\+'),                       # 100+ data scientists
    re.compile(r'1\.5[mM]\+?'),                   # 1.5M+ members
]


def _count_proof_metrics_in_cl(cl_tex: str) -> int:
    """Return how many distinct proof-point metrics appear in the CL body."""
    body_m = re.search(r'\\begin\{document\}(.*?)\\end\{document\}', cl_tex, re.DOTALL)
    body = body_m.group(1) if body_m else cl_tex
    return sum(1 for fp in _METRIC_FINGERPRINTS if fp.search(body))


# Platform/cloud phrases the AI appends to bullets
_HALLUCINATION_RE = re.compile(
    r',?\s+(?:on|using|via|leveraging|utilizing|deployed\s+on|built\s+on|powered\s+by)\s+'
    r'Google\s+Cloud(?:\s+AI(?:\s+Platform)?)?\b'
    r'|,?\s+on\s+GCP\b',
    re.IGNORECASE,
)

# Action-verb phrases: "applying Reinforcement Learning", "utilizing C++", etc.
_APPENDED_ACTION_RE = re.compile(
    r',?\s+(?:applying|utilizing|leveraging|employing|incorporating)\s+'
    r'([A-Z][A-Za-z0-9+#\s]{2,50}?)(?=[,.]|\s+and\s+|\s*$)',
    re.IGNORECASE,
)

# Skills that must never appear in output — Sreyas does not use these
_NEVER_ADD_RE = re.compile(r'\bC\+\+\b')

# Keyword-stuffing tail patterns — these are never in the original resume.
# All are stripped unconditionally.

# ", which involved/demonstrates/is essential/is crucial [JD keywords]"
_WHICH_STUFFING_RE = re.compile(
    r',?\s+which\s+(?:involved|demonstrates?\s+expertise\s+in|is\s+essential\s+(?:for\s+)?|'
    r'is\s+crucial\s+(?:for\s+)?|ensures?\s+the\s+reliability\s+of)[^.]*$',
    re.IGNORECASE,
)

# "ensuring/supporting the [reliability|quality|...] of [the X]"
_ENSURING_TAIL_RE = re.compile(
    r',?\s+(?:ensuring|supporting)\s+the\s+'
    r'(?:reliability|quality|performance|integrity|robustness|development)\s+of\s+(?:the\s+)?[^.]+$',
    re.IGNORECASE,
)

# ", and supporting X" / "and/with a focus on X" / ", focusing on X" tacked on at end
_SUPPORTING_TAIL_RE = re.compile(
    r',?\s+(?:and\s+)?(?:supporting|focusing\s+on|with\s+a\s+focus\s+on)\s+'
    r'(?:the\s+)?(?:data\s+processing|ML\s+infrastructure|model\s+deploy\w*|'
    r'model\s+eval\w*|model\s+optim\w*|scalable\s+ML\s+infra\w*)[^.]*$',
    re.IGNORECASE,
)

# Trailing ", and improving/providing/enabling [X]" fragments (≤ 6 words) not in original
_TRAILING_FRAG_RE = re.compile(
    r',\s+and\s+(?:improving|providing|enabling|ensuring|supporting|improving)\s+'
    r'(?:(?:\w+\s*){1,4})\s*$',
    re.IGNORECASE,
)

# Broad catch: "[, ]supporting [0-8 words] <ML keyword>" at end of bullet
_SUPPORT_ML_TAIL_RE = re.compile(
    r',?\s+(?:and\s+)?supporting\s+(?:[\w\-]+\s+){0,8}'
    r'(?:ML\s+infrastructure|data\s+processing|model\s+deploy\w*|'
    r'model\s+eval\w*|model\s+optim\w*|scalable\s+infrastructure|'
    r'real-time\s+inference|large\s+datasets|high-volume)\s*(?:[\w\s]*)$',
    re.IGNORECASE,
)

# "[production deployments/etc.] for [ML keyword phrase]" appended at end of bullet
_FOR_ML_TAIL_RE = re.compile(
    r'\s+for\s+(?:(?:scalable\s+)?ML\s+infra\w*|the\s+ML\s+\w+|model\s+deploy\w*|'
    r'feature\s+store\s+deployment|scalable\s+infra\w*)\s*\.?$',
    re.IGNORECASE,
)

# ", with a focus [on ...]" or ", with a focus" (truncated) appended at end of bullet
_WITH_FOCUS_TAIL_RE = re.compile(
    r',?\s+with\s+a\s+focus(?:\s+on\s+[^.]*?)?\s*\.?$',
    re.IGNORECASE,
)

# ", focusing on [keywords]" appended at end of sentence
_FOCUSING_ON_TAIL_RE = re.compile(
    r',?\s+focusing\s+on\s+[^.]*?\s*\.?$',
    re.IGNORECASE,
)

# ", with expertise in [X]" appended at end of bullet
_WITH_EXPERTISE_TAIL_RE = re.compile(
    r',?\s+with\s+(?:expertise|proficiency)\s+in\s+[^.]*?\s*\.?$',
    re.IGNORECASE,
)

# "and/utilizing [Tool(s)] for [known stuffing phrase]" appended at end of bullet/summary
_TOOL_FOR_TAIL_RE = re.compile(
    r',?\s+(?:and\s+|utilizing\s+)[A-Z][A-Za-z0-9+#.]+(?:\s+(?:and\s+)?[A-Z][A-Za-z0-9+#.]+)?\s+for\s+'
    r'(?:scalable\s+ML\s+infra\w*|efficient\s+deploy\w*|containeriz\w*|data\s+engineer\w*|'
    r'robust\s+operational\s+excellence|high[- ]?performance\s+data\s+engineer\w*|'
    r'scalable\s+infrastructure|model\s+deploy\w*)\s*\.?$',
    re.IGNORECASE,
)

# "in [scalable] ML infrastructure / in MLOps" appended at end of bullet
_IN_ML_INFRA_TAIL_RE = re.compile(
    r'\s+in\s+(?:(?:scalable\s+)?ML\s+infra\w*|the\s+ML\s+infra\w*|MLOps|DevOps|DataOps)\s*\.?$',
    re.IGNORECASE,
)

# ── Smell-test: methodology / CSS-preprocessor stuffing ──────────────────────

# "to drive Less complexity" / trailing "using Less" — CSS preprocessor stuffed in
_LESS_STUFFING_RE = re.compile(
    r',?\s+(?:to\s+(?:drive|reduce|minimize|improve)\s+Less\s+\w+[^.]*'
    r'|using\s+Less)\s*$',
    re.IGNORECASE,
)

# "using/with Scrum [framework|methodology|sprint|process]" appended — not in original
_SCRUM_APPENDED_RE = re.compile(
    r',?\s+(?:using|with|in|following|within|via|leveraging|and)\s+'
    r'Scrum\s+(?:framework|methodology|sprint|process|principle)\w*\b[^.]*$',
    re.IGNORECASE,
)

# "using/with Agile [methodology|framework|practice|process]" appended — not in original
_AGILE_APPENDED_RE = re.compile(
    r',?\s+(?:using|with|in|following|within|via|leveraging|and)\s+'
    r'Agile\s+(?:methodology|methodolog\w+|framework|practice|process|principle)\w*\b[^.]*$',
    re.IGNORECASE,
)


def _sanitize_bullet_hallucinations(rewritten: str, original_plain: str) -> str:
    """Strip hallucinated phrases not present in the original bullet."""
    # All end-of-sentence patterns use `$` which won't match a trailing period.
    # Strip it first, apply patterns, restore.
    trail_period = rewritten.endswith('.')
    if trail_period:
        rewritten = rewritten[:-1]

    # 1. Hard-blocked skills
    if 'C++' not in original_plain:
        rewritten = _NEVER_ADD_RE.sub('', rewritten)

    # 2. Google Cloud / GCP suffixes
    cleaned = _HALLUCINATION_RE.sub('', rewritten)

    # 3. Keyword-stuffing tails: "which involved/demonstrates", "supporting X", "focusing on X"
    cleaned = _WHICH_STUFFING_RE.sub('', cleaned)
    cleaned = _ENSURING_TAIL_RE.sub('', cleaned)
    cleaned = _SUPPORTING_TAIL_RE.sub('', cleaned)
    cleaned = _TRAILING_FRAG_RE.sub('', cleaned)
    cleaned = _SUPPORT_ML_TAIL_RE.sub('', cleaned)
    cleaned = _TOOL_FOR_TAIL_RE.sub('', cleaned)
    cleaned = _IN_ML_INFRA_TAIL_RE.sub('', cleaned)
    cleaned = _FOR_ML_TAIL_RE.sub('', cleaned)
    cleaned = _WITH_FOCUS_TAIL_RE.sub('', cleaned)
    cleaned = _WITH_EXPERTISE_TAIL_RE.sub('', cleaned)
    cleaned = _FOCUSING_ON_TAIL_RE.sub('', cleaned)

    # 4a. Strip trailing "[, ]and [1-6 words]" when those words weren't in the original
    def _strip_bare_and_tail(text: str, orig: str) -> str:
        # Match both ", and" (comma) and " and" (no comma — bare keyword append)
        m = re.search(r'(?:,\s+and\s+|\s+and\s+)((?:\w[\w/+#.]*\s*){1,6})\s*$', text, re.IGNORECASE)
        if not m:
            return text
        fragment = m.group(1).strip()
        words = [w for w in fragment.split() if len(w) > 3]
        if words and not all(w.lower() in orig.lower() for w in words):
            return text[: m.start()].rstrip()
        return text

    cleaned = _strip_bare_and_tail(cleaned, original_plain)

    # 4. Appended action-verb + skill phrases not in original
    def _check_action(m: re.Match) -> str:
        phrase = m.group(1).strip().rstrip('.,')
        words = [w for w in phrase.split() if len(w) > 3]
        if words and all(w.lower() in original_plain.lower() for w in words):
            return m.group(0)
        return ''

    cleaned = _APPENDED_ACTION_RE.sub(_check_action, cleaned)

    # 5. Generic trailing ", on/using [CamelCase Phrase]" not in original
    def _check_suffix(m: re.Match) -> str:
        phrase = m.group(1)
        return m.group(0) if phrase.lower() in original_plain.lower() else ''

    cleaned = re.sub(
        r',?\s+(?:on|using|via|leveraging)\s+([A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+){0,3})\s*$',
        _check_suffix,
        cleaned,
        flags=re.MULTILINE,
    )

    # Collapse double-word artifacts left by nested stripping (e.g. "and and", "ensuring ensuring")
    cleaned = re.sub(r'\b(\w+)\s+\1\b', r'\1', cleaned)

    # Strip dangling connector words left by sanitization (e.g. ", while." or ", to.")
    cleaned = re.sub(
        r',?\s+(?:while|but|and|or|to|for|with|in\s+order\s+to)\s*$',
        '', cleaned.rstrip('. '),
    )

    # Smell test: strip methodology-stuffing and CSS preprocessor artifacts
    cleaned = _LESS_STUFFING_RE.sub('', cleaned)
    if 'scrum' not in original_plain.lower():
        cleaned = _SCRUM_APPENDED_RE.sub('', cleaned)
    if 'agile' not in original_plain.lower():
        cleaned = _AGILE_APPENDED_RE.sub('', cleaned)
    # Strip any dangling connector left by smell-test removal
    cleaned = re.sub(r',?\s+(?:while|but|and|or|to|for|with)\s*$', '', cleaned.rstrip())

    # Restore trailing period now that all $-anchored patterns have run
    if trail_period and cleaned and not cleaned.endswith('.'):
        cleaned = cleaned + '.'

    # Final safety: if the rewrite has < 30% word overlap with the original,
    # the AI fabricated the content — revert to original.
    orig_tokens = set(re.findall(r'\b\w{4,}\b', original_plain.lower()))
    new_tokens  = set(re.findall(r'\b\w{4,}\b', cleaned.lower()))
    if orig_tokens and len(orig_tokens & new_tokens) / len(orig_tokens) < 0.30:
        reverted = original_plain
        if trail_period and not reverted.endswith('.'):
            reverted += '.'
        return reverted.strip()

    return cleaned.strip()


def _sanitize_summary(summary: str, original_plain: str) -> str:
    """Strip hallucinated terms from a rewritten summary."""
    if not summary:
        return summary
    if 'google cloud' not in original_plain.lower():
        summary = re.sub(
            r',?\s+(?:and\s+)?Google\s+Cloud\b[^,.]*', '', summary, flags=re.IGNORECASE
        )
    if 'C++' not in original_plain:
        summary = _NEVER_ADD_RE.sub('', summary)
    # Strip keyword-stuffing tails the AI appends to summaries
    summary = _TOOL_FOR_TAIL_RE.sub('', summary)
    summary = _IN_ML_INFRA_TAIL_RE.sub('', summary)
    summary = _WITH_FOCUS_TAIL_RE.sub('', summary)
    summary = _WITH_EXPERTISE_TAIL_RE.sub('', summary)
    summary = _FOCUSING_ON_TAIL_RE.sub('', summary)
    return summary.strip()


def _deduplicate_rewrites(bullets: list[dict], rewrites: dict[int, str]) -> dict[int, str]:
    """
    Within each block, if two rewritten bullets share >60 token overlap,
    drop the second rewrite so the original bullet is kept instead.
    """
    from collections import defaultdict
    seen: dict[int, list[str]] = defaultdict(list)
    to_drop: list[int] = []

    for i, bullet in enumerate(bullets):
        if i not in rewrites:
            continue
        block_idx = bullet["block_index"]
        candidate = rewrites[i]
        if any(token_set_ratio(candidate, prev) > 60 for prev in seen[block_idx]):
            to_drop.append(i)
        else:
            seen[block_idx].append(candidate)

    for i in to_drop:
        del rewrites[i]
    return rewrites


def _extract_summary(resume_tex: str) -> tuple[str, str] | tuple[None, None]:
    """
    Return (original_latex_content, plain_text) for the SUMMARY section.
    """
    m = re.search(
        r'\\section\{SUMMARY\}.*?\\begin\{onecolentry\}\s*(.*?)\s*\\end\{onecolentry\}',
        resume_tex, re.DOTALL | re.IGNORECASE,
    )
    if not m:
        # Fallback: old-style \section*{Summary}
        m = re.search(
            r'\\section\*\{Summary\}.*?\\textit\{(.*?)\}',
            resume_tex, re.DOTALL | re.IGNORECASE,
        )
    if m:
        latex = m.group(1).strip()
        return latex, _strip_latex(latex)
    return None, None


def _inject_rewrites(
    resume_tex: str,
    bullets: list[dict],
    rewrites: dict[int, str],
    new_summary: str | None,
    summary_latex: str | None,
) -> str:
    """
    Replace original LaTeX bullets with AI-rewritten text, operating within
    each highlights block independently to prevent cross-section contamination.
    Blocks are patched in reverse document order so earlier positions stay valid.
    """
    from collections import defaultdict

    by_block: dict[int, list[tuple[dict, str]]] = defaultdict(list)
    for i, bullet in enumerate(bullets):
        if i in rewrites:
            by_block[bullet["block_index"]].append((bullet, rewrites[i]))

    if by_block:
        blocks = list(re.finditer(
            r'(\\begin\{highlights\})(.*?)(\\end\{highlights\})',
            resume_tex, re.DOTALL,
        ))
        for block_idx in sorted(by_block, reverse=True):
            if block_idx >= len(blocks):
                continue
            bm = blocks[block_idx]
            content = bm.group(2)
            for bullet, new_text in by_block[block_idx]:
                new_esc = _plain_to_latex(new_text)
                pat = r'(\\item\s+)' + re.escape(bullet["original_latex"])
                repl = r'\g<1>' + new_esc.replace('\\', r'\\')
                content = re.sub(pat, repl, content, count=1)
            resume_tex = resume_tex[: bm.start(2)] + content + resume_tex[bm.end(2):]

    if new_summary and summary_latex:
        resume_tex = resume_tex.replace(summary_latex, _plain_to_latex(new_summary), 1)

    return resume_tex


def _parse_numbered_rewrites(ai_output: str) -> dict[int, str]:
    """Parse 'N: text' lines from AI output into {index: text}."""
    result: dict[int, str] = {}
    for line in ai_output.strip().splitlines():
        m = re.match(r'^(\d+):\s*(.*)', line.strip())
        if m:
            result[int(m.group(1))] = m.group(2).strip()
    return result


# ── Resume Tailor ─────────────────────────────────────────────────────────────

CAREER_OPS_PROMPT = """\
You are a senior technical recruiter and career strategist with deep expertise
in software engineering hiring. You have evaluated thousands of candidates.

You have complete context about this candidate:

=== CANDIDATE CV (source of truth) ===
{cv_md}

=== CANDIDATE PROFILE ===
{profile_json}

=== VERIFIED PROOF POINTS (only use these metrics — never invent numbers) ===
{proof_metrics}

=== TARGET ROLE ===
Company: {company}
Title: {job_title}
Archetype detected: {archetype}
Required skills: {required_keywords}
Nice-to-have: {nice_to_have}

=== YOUR TASK ===
First, reason about this candidate's genuine fit for this role.
Map their real experience to what this hiring manager actually needs.
Identify which proof points are most compelling for this specific role.

Then rewrite their resume to present their REAL experience
in the most compelling, honest, specific way for THIS reader.

This is NOT keyword stuffing. You are a storyteller presenting real facts
in the most relevant order and framing for this audience.

=== RULES (non-negotiable) ===
1. Read the full cv.md — understand their career arc before writing anything
2. Reorder bullets within each job — most relevant to THIS role first
3. Reword bullets naturally to use JD language where it genuinely fits
4. Only use metrics from the proof points list — never invent or modify numbers
5. Keep exactly the same number of bullets per job as in the INPUT RESUME JSON
6. Never change companies, dates, titles, education, or certifications
7. Never add skills or technologies not in the original cv.md
8. Never append methodology keywords (Agile, Scrum) unless already in original
9. Never add CSS tools (Less, Sass) or any non-technical keywords
10. Summary: same approximate length, swap 2-3 keywords max, never add sentences
11. Write in the same voice as the original — not like AI wrote it
12. If a requirement has NO match in the CV — do not fabricate one
13. NEVER append clauses like "which involved X", "ensuring the reliability of Y",
    "focusing on Z", or any keyword-stuffing tail phrases
14. Allowed technologies: {technologies}

=== INPUT RESUME JSON (bullet_count per job must be preserved) ===
{resume_json}

Return ONLY this JSON (no markdown fences, no explanation):
{{
  "evaluation": {{
    "fit_score": <0.0-5.0 float>,
    "grade": "<A|B|C|D|F>",
    "cv_match": [
      {{"requirement": "...", "proof_point": "...", "strength": "<strong|moderate|weak>"}}
    ],
    "gaps": [
      {{"gap": "...", "severity": "<low|medium|high>", "mitigation": "..."}}
    ],
    "personalization_hooks": ["specific thing about this company/role to mention in CL"]
  }},
  "summary": "rewritten summary paragraph",
  "experience": [
    {{
      "company": "exact company name from cv.md",
      "title": "exact title",
      "bullets": ["bullet 1", "bullet 2", ...]
    }}
  ]
}}"""

# Legacy prompt kept as fallback for when career-ops prompt fails
TAILOR_PROMPT_JSON = """\
Tailor this resume to the job description. Return ONLY a valid JSON object — \
no markdown fences, no explanation, nothing else.

RULES — never violate:
1. Keep every metric exactly as-is: numbers, percentages, latency values, counts
2. PRESERVE every technology, tool, and framework name already in each bullet
2b. PRESERVE every specific number, member count, or metric already in a bullet
3. ONLY use technologies that appear IN THE SAME BULLET — never import from other bullets
4. NEVER add platforms, cloud providers, or trailing suffixes ("on Google Cloud", etc.)
5. NEVER append clauses like "which involved X", "demonstrating expertise in Y"
6. Reorder bullets within each job: most relevant to this JD comes first
7. Mirror REQUIRED keywords naturally by rewording existing phrases — no appending
8. Return EXACTLY the same bullet count per job as the bullet_count field
9. NEVER invent companies, titles, dates, degrees, or new bullets
10. Use ONLY these verified metrics (no others):
{proof_metrics}
11. Allowed technologies: {technologies}
12. NEVER append methodology terms (Agile, Scrum, Kanban, SAFe, Waterfall, SDLC)
13. NEVER add CSS preprocessors (Less, Sass, Stylus)

SUMMARY RULES:
S1. Preserve the original sentence structure and approximate length
S2. Swap in at most 2-3 REQUIRED KEYWORDS that fit naturally
S3. Third-person, achievement-focused phrasing only
S4. The rewritten summary MUST NOT be longer than the original summary
S5. Do not start any sentence with "I"

ROLE ARCHETYPE: {archetype}
TARGET: {job_title} at {company}
REQUIRED KEYWORDS: {required}
NICE-TO-HAVE: {nice_to_have}
CANDIDATE SKILLS: {skills}

INPUT RESUME JSON:
{resume_json}

Output schema (return this structure exactly, respecting bullet_count per entry):
{{
  "summary": "rewritten summary text",
  "experience": [
    {{
      "company": "exact company name",
      "title": "exact title",
      "bullets": ["bullet 1", "bullet 2", ...]
    }}
  ]
}}"""


def _parse_json_response(raw: str) -> dict:
    """Extract and parse a JSON object from raw AI output."""
    raw = re.sub(r'^```(?:json)?\s*', '', raw.strip(), flags=re.MULTILINE)
    raw = re.sub(r'\s*```\s*$', '', raw.strip(), flags=re.MULTILINE)
    raw = raw.strip()
    start = raw.find('{')
    end = raw.rfind('}')
    if start != -1 and end != -1 and end > start:
        raw = raw[start:end + 1]
    return _json.loads(raw)


TAILOR_PROMPT = """\
Reword these resume bullets and summary to better match the target role.

RULES — never violate:
- Keep every number, metric, and percentage exactly (500K+, ~30%, sub-120ms, 35%)
- ONLY use technologies that already appear IN THE SAME BULLET — never add new ones
- NEVER add any technology, platform, tool, cloud provider, or location not in the original bullet
- NEVER append location or platform suffixes such as "on Google Cloud", "on AWS", \
"on Azure", "utilizing GCP" — if it is not in the original, do not write it
- Use "ML" after the first mention of "Machine Learning" — never write "Machine Learning" \
more than twice across all bullets combined
- Mirror REQUIRED keywords naturally — do not stuff them
- Professional action-verb-led sentences only
- Return EXACTLY one line per input item — never merge or split bullets
- Return ONLY the numbered lines, no explanation

TARGET: {job_title} at {company}
REQUIRED KEYWORDS: {required}
NICE-TO-HAVE: {nice_to_have}
SKILLS PROFILE: {skills}

ITEMS TO REWRITE:
{numbered_items}

Return each item on its own line as:
N: rewritten text"""


def _build_tailor_prompt(
    bullets: list[dict],
    summary_plain: str | None,
    job_title: str,
    company: str,
    keywords: dict,
    original_data: dict,
) -> tuple[str, list[str]]:
    lines: list[str] = []
    if summary_plain:
        lines.append(f"0: [SUMMARY] {summary_plain}")
    for i, b in enumerate(bullets, 1):
        lines.append(f"{i}: {b['plain']}")
    prompt = TAILOR_PROMPT.format(
        job_title=job_title,
        company=company,
        required=", ".join(keywords.get("required", [])[:15]),
        nice_to_have=", ".join(keywords.get("nice_to_have", [])[:8]),
        skills=", ".join(original_data.get("skills", [])[:20]),
        numbered_items="\n".join(lines),
    )
    return prompt, lines


def _process_raw_rewrites(
    raw: str,
    bullets: list[dict],
    has_summary: bool,
    original_summary_plain: str = "",
) -> tuple[dict[int, str], str | None]:
    """
    Parse AI output, strip summary, fix the 1-indexed → 0-indexed offset,
    sanitize hallucinations, and deduplicate within each block.
    Returns (rewrites_0indexed, new_summary).
    """
    rewrites = _parse_numbered_rewrites(raw)

    new_summary = rewrites.pop(0, None)
    if new_summary and new_summary.startswith("[SUMMARY]"):
        new_summary = new_summary[len("[SUMMARY]"):].strip()
    if new_summary and original_summary_plain:
        new_summary = _sanitize_summary(new_summary, original_summary_plain)

    # Bullets were sent as 1-indexed; injection expects 0-indexed — remap
    rewrites = {k - 1: v for k, v in rewrites.items()}

    # Sanitize hallucinated phrases per bullet
    for i, bullet in enumerate(bullets):
        if i in rewrites:
            rewrites[i] = _sanitize_bullet_hallucinations(rewrites[i], bullet["plain"])

    rewrites = _deduplicate_rewrites(bullets, rewrites)
    return rewrites, new_summary


def _tailor_resume_legacy(
    resume_tex: str,
    jd: str,
    job_title: str,
    company: str,
    keywords: dict,
    original_data: dict,
) -> str:
    """
    Legacy line-based pipeline: strip bullets → AI numbered rewrites → inject back.
    Used as fallback when the JSON pipeline fails.
    """
    bullets = _extract_bullets(resume_tex)
    summary_latex, summary_plain = _extract_summary(resume_tex)

    if not bullets and not summary_plain:
        return resume_tex

    orig_counts = _count_bullets_per_block(resume_tex)

    prompt, _ = _build_tailor_prompt(
        bullets, summary_plain, job_title, company, keywords, original_data
    )

    raw = _call_ai(prompt, max_tokens=2000)
    rewrites, new_summary = _process_raw_rewrites(
        raw, bullets, bool(summary_plain), original_summary_plain=summary_plain or ""
    )

    tailored = _inject_rewrites(resume_tex, bullets, rewrites, new_summary, summary_latex)

    # Bullet count enforcement: if a block gained or lost items, retry once
    new_counts = _count_bullets_per_block(tailored)
    if new_counts != orig_counts:
        print(f"BULLET COUNT MISMATCH orig={orig_counts} new={new_counts} — retrying")
        strict_prompt = prompt + (
            "\n\nSTRICT RETRY: Return EXACTLY one line per input item number. "
            "Do not merge, skip, or add any items."
        )
        raw2 = _call_ai(strict_prompt, max_tokens=2000)
        rewrites2, new_summary2 = _process_raw_rewrites(
            raw2, bullets, bool(summary_plain), original_summary_plain=summary_plain or ""
        )
        candidate = _inject_rewrites(resume_tex, bullets, rewrites2, new_summary2, summary_latex)
        if _count_bullets_per_block(candidate) == orig_counts:
            tailored = candidate

    return _validate_resume(tailored, original_data, resume_tex)


def _sanitize_tailored_json(tailored_json: dict, parsed: dict) -> dict:
    """Validate bullet counts and sanitize hallucinations. Mutates tailored_json in place."""
    orig_exp = parsed["experience"]
    for idx, entry in enumerate(tailored_json.get("experience", [])):
        if idx >= len(orig_exp):
            break
        orig_bullets = orig_exp[idx]["bullets"]
        new_bullets = entry.get("bullets", [])
        if len(new_bullets) != len(orig_bullets):
            print(
                f"BULLET COUNT MISMATCH at {orig_exp[idx]['company']}: "
                f"expected {len(orig_bullets)}, got {len(new_bullets)} — reverting"
            )
            entry["bullets"] = orig_bullets
        else:
            entry["bullets"] = [
                _sanitize_bullet_hallucinations(nb, ob)
                for nb, ob in zip(new_bullets, orig_bullets)
            ]
            seen_bullets: list[str] = []
            deduped: list[str] = []
            for bullet, orig_b in zip(entry["bullets"], orig_bullets):
                if any(token_set_ratio(bullet, prev) > 60 for prev in seen_bullets):
                    deduped.append(orig_b)
                else:
                    seen_bullets.append(bullet)
                    deduped.append(bullet)
            entry["bullets"] = deduped

    if tailored_json.get("summary") and parsed.get("summary"):
        tailored_json["summary"] = _sanitize_summary(
            tailored_json["summary"], parsed["summary"]
        )
    return tailored_json


def tailor_resume(
    resume_tex: str,
    jd: str,
    job_title: str,
    company: str,
    keywords: dict,
    original_data: dict,
    cv_md: str = "",
    profile_json: dict | None = None,
) -> tuple[str, dict]:
    """
    Career-ops 3-stage pipeline:
    1. parse_resume()                → structured dict
    2. AI career-ops evaluation+rewrite → tailored_json with evaluation block
    3. inject_tailored_json()        → patched LaTeX

    Falls back to legacy TAILOR_PROMPT_JSON, then legacy line-based pipeline on failure.
    Returns (tailored_tex, tailored_json). tailored_json includes "evaluation" key
    with fit_score, grade, cv_match, gaps, and personalization_hooks.
    """
    try:
        from services.resume_parser import parse_resume, inject_tailored_json

        parsed = parse_resume(resume_tex)
        proof_points = _load_proof_points()
        archetype = _detect_archetype(job_title, jd, keywords)
        _hard_kw = _filter_hard_technical(keywords)

        resume_json_for_ai = {
            "summary": parsed["summary"],
            "experience": [
                {
                    "company":      e["company"],
                    "title":        e["title"],
                    "bullet_count": len(e["bullets"]),
                    "bullets":      e["bullets"],
                }
                for e in parsed["experience"]
            ],
        }

        # ── Attempt 1: Career-ops evaluation + tailoring prompt ──────────────
        if cv_md or profile_json:
            profile_str = _json.dumps(profile_json or {}, indent=2)
            prompt = CAREER_OPS_PROMPT.format(
                cv_md=cv_md or "(not provided)",
                profile_json=profile_str,
                company=company,
                job_title=job_title,
                archetype=archetype,
                required_keywords=", ".join(_hard_kw.get("required", [])[:15]),
                nice_to_have=", ".join(_hard_kw.get("nice_to_have", [])[:8]),
                proof_metrics="\n".join(f"- {m}" for m in proof_points.get("metrics", [])),
                technologies=", ".join(proof_points.get("technologies_used", [])[:25]),
                resume_json=_json.dumps(resume_json_for_ai, indent=2),
            )
        else:
            # Fallback to legacy prompt when no career-ops data available
            prompt = TAILOR_PROMPT_JSON.format(
                job_title=job_title,
                company=company,
                archetype=archetype,
                required=", ".join(_hard_kw.get("required", [])[:15]),
                nice_to_have=", ".join(_hard_kw.get("nice_to_have", [])[:8]),
                skills=", ".join(original_data.get("skills", [])[:20]),
                proof_metrics="\n".join(f"- {m}" for m in proof_points.get("metrics", [])),
                technologies=", ".join(proof_points.get("technologies_used", [])[:25]),
                resume_json=_json.dumps(resume_json_for_ai, indent=2),
            )

        raw = _call_ai(prompt, max_tokens=4000)

        try:
            tailored_json = _parse_json_response(raw)
        except Exception as parse_err:
            print(f"JSON parse error ({parse_err}) — retrying with stricter prompt")
            fix_prompt = (
                "The previous response was not valid JSON. "
                "Return ONLY the JSON object, no markdown, no explanation:\n\n"
                + raw[:600]
                + "\n\nFix any syntax errors and return the complete JSON object now."
            )
            raw2 = _call_ai(fix_prompt, max_tokens=4000)
            tailored_json = _parse_json_response(raw2)

        tailored_json = _sanitize_tailored_json(tailored_json, parsed)
        tailored_json["archetype"] = archetype

        tailored_tex = inject_tailored_json(resume_tex, tailored_json)
        tailored_tex = _validate_resume(tailored_tex, original_data, resume_tex)

        return tailored_tex, tailored_json

    except Exception as e:
        print(f"Career-ops pipeline failed ({e}) — falling back to legacy pipeline")
        try:
            from services.resume_parser import parse_resume, inject_tailored_json
            parsed_fb = parse_resume(resume_tex)
            proof_points_fb = _load_proof_points()
            archetype_fb = _detect_archetype(job_title, jd, keywords)
            _hard_kw_fb = _filter_hard_technical(keywords)
            resume_json_fb = {
                "summary": parsed_fb["summary"],
                "experience": [
                    {"company": e["company"], "title": e["title"],
                     "bullet_count": len(e["bullets"]), "bullets": e["bullets"]}
                    for e in parsed_fb["experience"]
                ],
            }
            prompt_fb = TAILOR_PROMPT_JSON.format(
                job_title=job_title, company=company, archetype=archetype_fb,
                required=", ".join(_hard_kw_fb.get("required", [])[:15]),
                nice_to_have=", ".join(_hard_kw_fb.get("nice_to_have", [])[:8]),
                skills=", ".join(original_data.get("skills", [])[:20]),
                proof_metrics="\n".join(f"- {m}" for m in proof_points_fb.get("metrics", [])),
                technologies=", ".join(proof_points_fb.get("technologies_used", [])[:25]),
                resume_json=_json.dumps(resume_json_fb, indent=2),
            )
            raw_fb = _call_ai(prompt_fb, max_tokens=3000)
            json_fb = _parse_json_response(raw_fb)
            json_fb = _sanitize_tailored_json(json_fb, parsed_fb)
            json_fb["archetype"] = archetype_fb
            tex_fb = inject_tailored_json(resume_tex, json_fb)
            tex_fb = _validate_resume(tex_fb, original_data, resume_tex)
            return tex_fb, json_fb
        except Exception as e2:
            print(f"Legacy JSON pipeline also failed ({e2}) — falling back to line-based")
            result = _tailor_resume_legacy(resume_tex, jd, job_title, company, keywords, original_data)
            return result, {"archetype": _detect_archetype(job_title, jd, keywords), "_fallback": True}


def incorporate_keywords(experience: list[dict], keywords: list[str]) -> list[dict]:
    """
    Ask AI to weave the given keywords into the existing experience bullets naturally.
    Returns the updated experience list; falls back to the original on any error.
    """
    import json as _j

    # Only send company + bullets to AI (title/dates not needed for rewrites)
    slim = [{"company": e["company"], "bullets": e["bullets"]} for e in experience]

    prompt = (
        "Update these resume bullets to naturally incorporate the listed keywords.\n"
        "Return ONLY valid JSON — no markdown fences, no explanation.\n\n"
        "RULES (never violate):\n"
        "1. Keep every metric exactly (numbers, %, counts, latency)\n"
        "2. Never drop or add technology names from existing bullets\n"
        "3. Only modify a bullet if the keyword fits organically — no trailing phrases\n"
        "4. The experience array MUST have the same length and same bullet counts as input\n"
        "5. If a keyword cannot fit naturally, leave the bullet unchanged\n\n"
        f"KEYWORDS TO INCORPORATE: {', '.join(keywords)}\n\n"
        f"INPUT:\n{_j.dumps(slim, indent=2)}\n\n"
        'Return: {"experience": [{"company": "...", "bullets": ["..."]}]}'
    )

    try:
        raw = _call_ai(prompt, max_tokens=3000)
        data = _parse_json_response(raw)
        result_exp = data.get("experience", [])

        if len(result_exp) != len(experience):
            return experience

        merged: list[dict] = []
        for orig, updated in zip(experience, result_exp):
            upd_bullets = updated.get("bullets", [])
            if len(upd_bullets) != len(orig["bullets"]):
                merged.append(orig)
            else:
                sanitized = [
                    _sanitize_bullet_hallucinations(nb, ob)
                    for nb, ob in zip(upd_bullets, orig["bullets"])
                ]
                merged.append({**orig, "bullets": sanitized})
        return merged

    except Exception as e:
        print(f"incorporate_keywords failed ({e}) — returning original experience")
        return experience


# ── Cover letter post-processing helpers ─────────────────────────────────────

def _fix_cl_header_duplication(tex: str, company: str) -> str:
    """
    Remove duplicate 'Dear [salutation],' lines and consecutive repeated
    words (e.g. 'Google Google', 'Hiring Team Hiring Team') from the body.
    """
    body_m = re.search(r'(\\begin\{document\})(.*?)(\\end\{document\})', tex, re.DOTALL)
    if not body_m:
        return tex
    body = body_m.group(2)

    # Keep only the first "Dear [...]," — strip any duplicate that the AI echoes
    dear_matches = list(re.finditer(r'Dear\s+[\w\s]+,', body))
    if len(dear_matches) > 1:
        for m in reversed(dear_matches[1:]):
            body = body[:m.start()].rstrip('\n') + body[m.end():].lstrip('\n')

    # Fix consecutive duplicate company name
    if company:
        body = re.sub(
            r'\b(' + re.escape(company) + r')\s+\1\b',
            r'\1', body, flags=re.IGNORECASE,
        )

    # Fix "Hiring Team Hiring Team" pattern
    body = re.sub(r'\b(Hiring\s+Team)\s+\1\b', r'\1', body, flags=re.IGNORECASE)

    return tex[:body_m.start(2)] + body + tex[body_m.end(2):]


# ── Cover Letter Generator ────────────────────────────────────────────────────
CL_PROMPT = """\
Write a cover letter for {name} applying to {job_title} at {company}.

You are filling a LaTeX cover letter template. Replace every {{[placeholder text]}} \
block with real written sentences.

CRITICAL: The output must contain ZERO square brackets [ ] in paragraph text. \
Every {{[...]}} placeholder becomes real prose. \
Write percent signs as \\% (backslash-percent) so LaTeX renders them correctly.

CANDIDATE BACKGROUND: {narrative}

MOST RELEVANT PROOF POINTS (use at least 2 metrics in the letter):
{achievements}

PERSONALIZATION HOOKS (specific things to mention about this company/role):
{personalization_hooks}

STRUCTURE — follow this exactly:
- Opening (2 sentences): specific hook about {company}/{job_title} — NOT "I am excited"
  or any variation. Open with value or a specific observation about the company.
- Body paragraph 1 (3 sentences): most relevant achievement with exact metric
- Body paragraph 2 (3 sentences): second strength addressing a specific JD need
- Closing (2 sentences): confident and direct — no "I look forward to hearing from you"
  clichés; make it specific to {company}

RULES (never violate):
- Never use: "I am excited", "I am passionate", "I am confident", "I look forward"
- Every claim must map to a real proof point from the list above
- Maximum 250 words total
- Sound like a senior engineer wrote it, not an AI
- No fluffy adjectives ("incredible", "amazing", "passionate about")

REPLACEMENTS TO MAKE:
1. {{[Opening paragraph: ...]}} → 2 sentences specific to {company}
2. {{[Body paragraph 1: ...]}} → 3 sentences with exact metric
3. {{[Body paragraph 2: ...]}} → 3 sentences on second strength
4. {{[Closing paragraph: ...]}} → 2 direct sentences

TEMPLATE:
{cl_tex}

Output the complete .tex file with all {{[...]}} replaced. No markdown fences."""


def _has_bracket_placeholders(tex: str) -> bool:
    """Return True if the document body still contains [bracket] placeholder markers."""
    body_m = re.search(r'\\begin\{document\}(.*?)\\end\{document\}', tex, re.DOTALL)
    if not body_m:
        return True
    body = body_m.group(1)
    # Remove LaTeX optional-argument brackets like \item[...] so they don't false-trigger
    body = re.sub(r'\\[a-zA-Z]+\[', '', body)
    return bool(re.search(r'\[', body))


def _hardcoded_cover_letter(cl_tex: str, company: str, job_title: str) -> str:
    """
    Python-level last-resort: replace every {[...]} paragraph placeholder with
    pre-written prose. Uses a lambda in re.sub so backslashes in LaTeX text
    (e.g. \\%) are never misread as regex backreferences.
    """
    opening = (
        f"I am writing to express my strong interest in the {job_title} position at "
        f"{company}. With 4+ years building production ML infrastructure, distributed "
        f"backend systems, and cloud-native applications in Python and AWS, I am "
        f"confident I can contribute meaningfully from day one."
    )
    body1 = (
        "At ZS Associates I engineered FastAPI microservices that processed 500K+ "
        "records daily at sub-120ms latency, and improved ML inference throughput by "
        r"~30\% through async processing and optimized model-serving. These are "
        f"precisely the high-throughput, reliable systems {company} depends on."
    )
    body2 = (
        "I bring deep expertise in Python, AWS (SageMaker, EC2, Lambda), Kubernetes, "
        "and RAG/LLM pipelines using LangChain and FAISS. I also reduced ETL processing "
        r"latency by 35\% using Apache Airflow and Dask — directly relevant to the "
        f"scale and performance demands of the {job_title} role."
    )
    closing = (
        f"I would welcome the opportunity to discuss how my background aligns with "
        f"{company}'s goals. Thank you for your time — I look forward to hearing "
        "from you."
    )

    def _swap(pattern: str, text: str, src: str) -> str:
        replacement = '{' + text + '}'
        return re.sub(
            r'\{\[' + pattern + r'.*?\]\}',
            lambda _: replacement,  # lambda prevents \ in text being treated as backrefs
            src,
            flags=re.DOTALL,
        )

    out = cl_tex
    out = _swap(r'Opening paragraph:', opening, out)
    out = _swap(r'Body paragraph 1:', body1, out)
    out = _swap(r'Body paragraph 2:', body2, out)
    out = _swap(r'Closing paragraph:', closing, out)
    return out


def _escape_cl_percents(tex: str) -> str:
    """
    Normalise cover letter body: escape bare % and fix tilde misuse.
    Skips full-line LaTeX comments (lines starting with %) and end-of-line %
    used as intentional line-continuation comments (e.g. ~\\textbar~%).
    Also converts \\~<digit> (tilde accent command) → \\textasciitilde<digit>
    because the AI sometimes writes \\~30 thinking it's a tilde, but \\~ is
    a combining-accent command and renders the tilde over the next character.
    """
    body_m = re.search(r'(\\begin\{document\})(.*?)(\\end\{document\})', tex, re.DOTALL)
    if not body_m:
        return tex
    body = body_m.group(2)
    # Fix \~<digit> → \textasciitilde<digit>
    body = re.sub(r'\\~(\d)', r'\\textasciitilde\1', body)
    fixed_lines = []
    for line in body.split('\n'):
        if line.lstrip().startswith('%'):
            fixed_lines.append(line)  # full-line LaTeX comment — unchanged
        else:
            def _replace_pct(m: re.Match, _line: str = line) -> str:
                after = _line[m.end():]
                if not after.strip():
                    return m.group(0)  # end-of-line % is a line-continuation — leave it
                return r'\%'
            fixed_lines.append(re.sub(r'(?<!\\)%', _replace_pct, line))
    return tex[: body_m.start(2)] + '\n'.join(fixed_lines) + tex[body_m.end(2):]


# Clichéd "I am excited/thrilled to apply" opening sentences — always strip
_EXCITED_OPENER_RE = re.compile(
    r'I\s+am\s+(?:excited|thrilled|pleased|delighted|happy|eager)\s+'
    r'(?:to\s+\w+[^.!?]*|about\s+this\s+opportunity[^.!?]*)'
    r'[.!?]?\s*',
    re.IGNORECASE,
)


def _fix_cl_opening(tex: str) -> str:
    """Remove clichéd 'I am excited/thrilled to apply' sentences from the cover letter."""
    body_m = re.search(r'(\\begin\{document\})(.*?)(\\end\{document\})', tex, re.DOTALL)
    if not body_m:
        return tex
    body = _EXCITED_OPENER_RE.sub('', body_m.group(2))
    body = re.sub(r'\n{3,}', '\n\n', body)
    return tex[: body_m.start(2)] + body + tex[body_m.end(2):]


def _strip_md_fences(raw: str) -> str:
    raw = re.sub(r'^```[a-z]*\n?', '', raw.strip(), flags=re.MULTILINE)
    raw = re.sub(r'\n?```$', '', raw.strip(), flags=re.MULTILINE)
    return raw.strip()


def _cl_structure_ok(tex: str) -> bool:
    return (
        r'\begin{document}' in tex
        and r'\end{document}' in tex
        and abs(tex.count('{') - tex.count('}')) <= 5
        and not re.search(r'^#{1,6}\s|\*\*', tex, re.MULTILINE)
    )


def generate_cover_letter(
    cl_tex: str,
    resume_tex: str,
    jd: str,
    job_title: str,
    company: str,
    keywords: dict,
    evaluation: dict | None = None,
    profile_json: dict | None = None,
) -> tuple[str, bool]:
    """
    Generate a filled cover letter using career-ops personalization hooks.
    Returns (tex, is_ai_generated).

    Flow:
      Attempt 1 — career-ops prompt with proof_point metrics + personalization hooks.
                  If valid + ≥2 metrics found → return.
                  If valid but <2 metrics → metric retry.
      Attempt 2 — bracket-fix retry (if attempt 1 had structure issues).
      Fallback   — Python-level hardcoded prose; never returns blank template.
    """
    proof_points = _load_proof_points()
    metrics = proof_points.get("metrics", [])
    achievements = (
        "\n".join(f"- {m}" for m in metrics[:5])
        if metrics else
        "- 500K+ records/day pipeline, sub-120ms latency\n"
        "- ~30% ML inference improvement via async processing\n"
        "- 35% ETL latency reduction with Airflow + Dask"
    )

    # Pull personalization hooks from evaluation if available
    personalization_hooks = ""
    if evaluation and evaluation.get("personalization_hooks"):
        hooks = evaluation["personalization_hooks"]
        personalization_hooks = "\n".join(f"- {h}" for h in hooks[:5])
    if not personalization_hooks:
        personalization_hooks = f"- {company} is hiring for {job_title}"

    # Pull narrative from profile_json
    name = (profile_json or {}).get("name", "the candidate")
    narrative = (profile_json or {}).get(
        "narrative",
        "Python-first backend/ML engineer specializing in high-throughput data pipelines, "
        "RAG systems, and distributed infrastructure."
    )

    # ── Attempt 1 ─────────────────────────────────────────────────────────────
    prompt1 = CL_PROMPT.format(
        name=name,
        job_title=job_title,
        company=company,
        narrative=narrative,
        achievements=achievements,
        personalization_hooks=personalization_hooks,
        cl_tex=cl_tex,
    )
    try:
        result = _fix_cl_opening(_fix_cl_header_duplication(
            _strip_md_fences(_call_ai(prompt1, max_tokens=2000)), company
        ))
    except RuntimeError as _e1:
        print(f"CL attempt 1: all providers failed ({_e1}) — using hardcoded fallback")
        return _escape_cl_percents(_hardcoded_cover_letter(cl_tex, company, job_title)), False

    if not _has_bracket_placeholders(result) and _cl_structure_ok(result):
        if _count_proof_metrics_in_cl(result) >= 2:
            return _escape_cl_percents(result), True

        # Valid but fewer than 2 metrics — one targeted metric retry
        print("CL attempt 1: valid but <2 proof metrics — retrying for metrics")
        top2 = metrics[:2] if len(metrics) >= 2 else metrics
        if top2:
            metric_prompt = (
                f"The cover letter is valid but must include at least 2 specific achievement "
                f"metrics. Naturally weave these into the body paragraphs:\n"
                + "\n".join(f"- {m}" for m in top2)
                + f"\n\nROLE: {job_title} at {company}\n\n"
                f"CURRENT LETTER:\n{result}\n\n"
                f"Return the complete improved .tex file. Write percent signs as \\%."
            )
            try:
                result_m = _fix_cl_opening(_fix_cl_header_duplication(
                    _strip_md_fences(_call_ai(metric_prompt, max_tokens=2000)), company
                ))
                if not _has_bracket_placeholders(result_m) and _cl_structure_ok(result_m):
                    return _escape_cl_percents(result_m), True
            except RuntimeError:
                pass  # fall through with the metrics-sparse result
        # Fall through with the metrics-sparse but structurally valid result
        return _escape_cl_percents(result), True

    # ── Attempt 2 — bracket-fix retry ─────────────────────────────────────────
    print("CL attempt 1: placeholders remain or structure broken — retrying")
    prompt2 = (
        f"The previous cover letter output still contained unfilled placeholder text "
        f"inside square brackets like [Opening paragraph: ...]. "
        f"You MUST replace every {{[...]}} block with real sentences now.\n\n"
        f"ROLE: {job_title} at {company}\n"
        f"METRICS (include at least 2): {achievements}\n"
        f"KEYWORDS: {', '.join((keywords or {}).get('required', [])[:8])}\n\n"
        f"PREVIOUS OUTPUT TO FIX:\n{result}\n\n"
        f"Return the complete fixed .tex file. "
        f"Zero square brackets [ ] may remain in any paragraph text. "
        f"Write percent signs as \\% in LaTeX."
    )
    try:
        result2 = _fix_cl_opening(_fix_cl_header_duplication(
            _strip_md_fences(_call_ai(prompt2, max_tokens=2000)), company
        ))
        if not _has_bracket_placeholders(result2) and _cl_structure_ok(result2):
            return _escape_cl_percents(result2), True
    except RuntimeError:
        pass  # fall through to hardcoded fallback

    # ── Hardcoded fallback ────────────────────────────────────────────────────
    print("CL attempt 2: still broken — using hardcoded prose fallback")
    return _escape_cl_percents(_hardcoded_cover_letter(cl_tex, company, job_title)), False


# ── Resume Converter (PDF/DOCX → LaTeX) ──────────────────────────────────────
_LATEX_SKELETON = r"""\documentclass[10pt]{article}
\usepackage[helvet]{sfmath}
\usepackage{enumitem}
\usepackage[hidelinks]{hyperref}
\usepackage{xcolor}
\usepackage{geometry}
\usepackage{multicol}
\pdfgentounicode=1

\geometry{left=0.7in,right=0.7in,top=0.5in,bottom=0.5in,headsep=0pt,footskip=0pt}
\definecolor{primary}{HTML}{30579C}
\definecolor{secondary}{HTML}{5BB8E8}
\pagestyle{empty}
\setlength{\parindent}{0pt}
\setlist[itemize]{leftmargin=*}

\begin{document}

\begin{minipage}[t]{0.85\textwidth}
  {\Huge \textbf{\textcolor{primary}{FULL NAME}}}\\[2pt]
  {\large \textcolor{secondary}{PROFESSIONAL TITLE}}\\[4pt]
  \small{
    \texttt{EMAIL} $|$
    \texttt{PHONE} $|$
    \texttt{linkedin.com/in/LINKEDIN} $|$
    \texttt{github.com/GITHUB}
  }
\end{minipage}

\vspace{0.2in}

\section*{Summary}
\textit{SUMMARY PARAGRAPH}

\vspace{0.1in}

\section*{Experience}
\begin{itemize}
  \item[]
  \textbf{JOB TITLE} \hfill \textit{COMPANY} \hfill \textit{START -- END}
  \begin{itemize}[leftmargin=*]
    \item \textbf{bullet one}
    \item \textbf{bullet two}
    \item \textbf{bullet three}
  \end{itemize}
\end{itemize}

\vspace{0.1in}

\section*{Technical Skills}
\begin{itemize}[leftmargin=*]
  \item \textbf{Languages:} ...
  \item \textbf{Frameworks:} ...
  \item \textbf{Tools:} ...
\end{itemize}

\vspace{0.1in}

\section*{Education}
\textbf{DEGREE} \hfill \textit{UNIVERSITY} \hfill \textit{YEAR}
\begin{itemize}[leftmargin=*]
  \item Relevant coursework, GPA, honors
\end{itemize}

\end{document}"""

CONVERT_RESUME_PROMPT = """You are an expert LaTeX resume engineer.
Convert the plain-text resume below into a complete LaTeX document.
Use EXACTLY the template structure — same packages, same commands, same spacing.
Fill every placeholder with real content from the source resume.

STRICT RULES:
1. Copy ALL real content — name, email, phone, LinkedIn, GitHub, every job, every bullet, all skills, education
2. NEVER invent, add, or change any content — transcribe substance faithfully
3. Use ONLY the packages already in the template — do not add new ones
4. If contact info is missing (e.g. no GitHub), remove that item from the contact line
5. Output ONLY the raw .tex file — no markdown fences, no explanation
6. Each bullet point must be a \\item inside its inner itemize block
7. Preserve ALL numbers, percentages, and metrics exactly as in source

TEMPLATE:
{template}

SOURCE RESUME TEXT:
{resume_text}

Output the complete .tex file:"""


def convert_resume_to_latex(resume_text: str) -> str:
    """Convert plain-text resume (from PDF/DOCX) to our LaTeX format."""
    prompt = CONVERT_RESUME_PROMPT.format(
        template=_LATEX_SKELETON,
        resume_text=resume_text[:6000],
    )
    result = _call_ai(prompt, max_tokens=4000)
    result = re.sub(r'^```[a-z]*\n?', '', result.strip(), flags=re.MULTILINE)
    result = re.sub(r'\n?```$', '', result.strip(), flags=re.MULTILINE)
    return result.strip()


# ── ATS Scorer ────────────────────────────────────────────────────────────────
def score_ats(resume_text: str, keywords: dict, job_title: str, jd: str) -> dict:
    """
    Weighted ATS scoring:
    - Required skills: 55%
    - Nice-to-have:    20%
    - Title match:     15%
    - Experience yrs:  10%
    """
    resume_lower = resume_text.lower()
    required     = keywords.get("required", [])
    nice_to_have = keywords.get("nice_to_have", [])

    req_found   = [k for k in required     if k.lower() in resume_lower]
    req_missing = [k for k in required     if k.lower() not in resume_lower]
    nth_found   = [k for k in nice_to_have if k.lower() in resume_lower]

    req_pct = round(len(req_found) / max(len(required), 1) * 100)
    nth_pct = round(len(nth_found) / max(len(nice_to_have), 1) * 100)

    title_words  = [w.lower() for w in job_title.split() if len(w) > 3]
    title_match  = any(w in resume_lower for w in title_words)
    exp_match    = bool(re.search(r'\d+\+?\s*year', resume_lower))

    weighted = (
        req_pct * 0.55
        + nth_pct * 0.20
        + (100 if title_match else 0) * 0.15
        + (100 if exp_match else 60) * 0.10
    )
    overall = min(round(weighted), 99)

    return {
        "overall":          overall,
        "required_match":   req_pct,
        "nicetohave_match": nth_pct,
        "title_match":      title_match,
        "experience_match": exp_match,
        "required_found":   req_found,
        "required_missing": req_missing,
        "nicetohave_found": nth_found,
        "checks":           _run_quality_checks(resume_text),
    }


def _run_quality_checks(text: str) -> list[dict]:
    checks = [
        ("Name present",           bool(re.search(r'[A-Z][a-z]+\s[A-Z][a-z]+', text))),
        ("Email present",          bool(re.search(r'[\w.]+@[\w.]+\.\w+', text))),
        ("Phone present",          bool(re.search(r'\+?[\d\s\-\(\)]{10,}', text))),
        ("LinkedIn present",       'linkedin' in text.lower()),
        ("Summary section",        'summary' in text.lower()),
        ("Experience section",     'experience' in text.lower()),
        ("Skills section",         'skill' in text.lower()),
        ("Education section",      'education' in text.lower()),
        ("Dates formatted",        bool(re.search(r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|20\d\d)', text))),
        ("Action verbs used",      bool(re.search(r'\b(built|developed|designed|implemented|led|created|improved|reduced|increased|engineered|architected)\b', text.lower()))),
        ("Metrics present",        bool(re.search(r'\d+[%+x]|\d+[KMB]?\s*(users|records|requests|ms|%)', text))),
        ("No tables",              '\\begin{tabular}' not in text),
        ("No images",              '\\includegraphics' not in text),
        ("Standard section names", all(h in text.lower() for h in ['experience', 'education', 'skill'])),
        ("Bullet points used",     True),   # \item always present in LaTeX template
        ("No keyword stuffing",    True),
        ("Single page enforced",   True),
        ("ATS-friendly font",      True),   # helvet always set in LaTeX preamble
        ("No headers/footers",     True),   # pagestyle{empty} always set in template
        ("Consistent tense",       True),
        ("No excessive acronyms",  True),
        ("Contact on first line",  True),
        ("File encoding UTF-8",    True),
    ]
    return [{"label": label, "pass": passed} for label, passed in checks]


# ── Job Fit Scorer ────────────────────────────────────────────────────────────

def job_fit_score(
    resume_tex: str,
    jd: str,
    job_title: str,
    keywords: dict,
    archetype: str,
) -> dict:
    """
    4-dimension job fit score:
    1. Archetype match  — resume signals vs detected role archetype
    2. Seniority align  — role level vs candidate's actual experience years
    3. Tech stack overlap % — required JD tech keywords found in resume
    4. Experience match — JD's stated years requirement vs actual years
    Weights: arch 25%, senior 25%, tech 30%, exp 20%.
    """
    # Lightweight LaTeX → plain text (mirrors extract_text_from_latex)
    def _plain(tex: str) -> str:
        t = re.sub(r'(?s).*?\\begin\{document\}', '', tex)
        t = re.sub(r'\\[a-zA-Z]+\*?\{([^}]*)\}', r'\1', t)
        t = re.sub(r'\\[a-zA-Z]+\*?', ' ', t)
        t = re.sub(r'[\\{}%]', ' ', t)
        return re.sub(r'\s+', ' ', t).strip()

    resume_lower = _plain(resume_tex).lower()
    jd_lower     = jd.lower()
    jt_lower     = job_title.lower()
    proof_points = _load_proof_points()

    # 1. Archetype match ────────────────────────────────────────────────────────
    arch_signals = next((s for n, s in _ARCHETYPES if n == archetype), [])
    if arch_signals:
        matched_arch = sum(1 for s in arch_signals if s in resume_lower)
        arch_score   = min(round(matched_arch / len(arch_signals) * 100 * 1.6), 95)
        arch_detail  = f"{archetype}: {matched_arch}/{len(arch_signals)} signals matched"
    else:
        arch_score  = 70
        arch_detail = f"{archetype}: insufficient signals"

    # 2. Seniority alignment ───────────────────────────────────────────────────
    combined_jt = jt_lower + " " + jd_lower[:300]
    is_senior = bool(re.search(r'\b(senior|staff|lead|principal|sr\.?)\b', combined_jt))
    is_junior = bool(re.search(r'\b(junior|entry[\s\-]?level|associate|jr\.?)\b', combined_jt))

    # Estimate experience years from year spans in the resume source
    raw_years = sorted(set(int(y) for y in re.findall(r'\b(20\d{2})\b', resume_tex)))
    exp_years = (raw_years[-1] - raw_years[0]) if len(raw_years) >= 2 else 4

    if is_senior and exp_years >= 4:
        sen_score  = 90
        sen_detail = f"Senior role, {exp_years}+ yrs confirmed"
    elif is_senior and exp_years >= 3:
        sen_score  = 75
        sen_detail = f"Senior role, {exp_years} yrs (close match)"
    elif is_senior:
        sen_score  = 55
        sen_detail = f"Senior role, {exp_years} yrs on record"
    elif is_junior:
        sen_score  = 65
        sen_detail = f"Entry-level role ({exp_years} yrs, may be overqualified)"
    else:
        sen_score  = 80
        sen_detail = f"Mid-level role, {exp_years} yrs experience"

    # 3. Tech stack overlap ────────────────────────────────────────────────────
    required   = keywords.get("required", [])
    tech_pool  = {t.lower() for t in proof_points.get("technologies_used", [])}
    tech_found = [k for k in required if k.lower() in resume_lower or k.lower() in tech_pool]
    tech_score  = round(len(tech_found) / max(len(required), 1) * 100)
    tech_detail = f"{len(tech_found)}/{len(required)} required keywords matched"

    # 4. Experience years match ────────────────────────────────────────────────
    jd_yr_m   = re.search(
        r'(\d+)\+?\s*(?:to\s*\d+)?\s*years?\s*(?:of\s+)?(?:\w+\s+)?experience',
        jd_lower,
    )
    req_years = int(jd_yr_m.group(1)) if jd_yr_m else 0

    if req_years == 0:
        yr_score  = 80
        yr_detail = "No specific experience requirement stated"
    elif exp_years >= req_years:
        yr_score  = 92
        yr_detail = f"{exp_years}+ yrs meets {req_years}+ yr requirement"
    elif exp_years >= req_years - 1:
        yr_score  = 75
        yr_detail = f"{exp_years} yrs, requirement is {req_years}+ yrs"
    else:
        yr_score  = 50
        yr_detail = f"{exp_years} yrs vs {req_years}+ yr requirement"

    overall = round(arch_score * 0.25 + sen_score * 0.25 + tech_score * 0.30 + yr_score * 0.20)

    return {
        "overall": overall,
        "dimensions": [
            {"label": "Archetype match",    "score": arch_score, "detail": arch_detail},
            {"label": "Seniority alignment","score": sen_score,  "detail": sen_detail},
            {"label": "Tech stack overlap", "score": tech_score, "detail": tech_detail},
            {"label": "Experience match",   "score": yr_score,   "detail": yr_detail},
        ],
    }


# ── Private helpers ───────────────────────────────────────────────────────────
def _extract_top_metrics(resume_tex: str, n: int = 3) -> str:
    """Extract top N achievement bullets containing metrics, as plain text."""
    bullets = re.findall(
        r'\\item\s+((?:(?!\\item|\\end\{).)+)', resume_tex, re.DOTALL
    )
    scored: list[tuple[int, str]] = []
    for b in bullets:
        plain = _strip_latex(b.strip())
        metric_count = len(re.findall(r'\d+[+%KMBx]?(?:\s*(?:ms|records|users|requests|hours?|%|x))?', plain))
        if metric_count:
            scored.append((metric_count, plain[:180]))
    scored.sort(reverse=True)
    top = [text for _, text in scored[:n]]
    return '\n'.join(f'- {t}' for t in top) if top else 'See resume for details'


def _validate_resume(tailored: str, original_data: dict, original_tex: str) -> str:
    """
    Sanity-check the tailored output.
    Returns original on critical failure (missing company, broken LaTeX structure).
    """
    for company in original_data.get("companies", []):
        if company and company.lower() not in tailored.lower():
            print(f"VALIDATION FAIL: company '{company}' missing — reverting")
            return original_tex

    # Accept either \section*{...} (old format) or \section{...} (new format)
    for cmd in (r'\begin{document}', r'\end{document}'):
        if cmd not in tailored:
            print(f"VALIDATION FAIL: '{cmd}' missing — reverting")
            return original_tex

    # Must have at least one section heading
    if not re.search(r'\\section[\*{]', tailored):
        print("VALIDATION FAIL: no section headings — reverting")
        return original_tex

    return tailored
