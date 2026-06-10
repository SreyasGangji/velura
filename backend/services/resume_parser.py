"""
resume_parser.py — Parse base_resume.tex into structured JSON and
inject AI-tailored content back into the original LaTeX without touching
any structure, spacing, or commands.
"""
import re
from utils.latex_helpers import strip_latex as _strip_latex, latex_escape as _latex_escape


# ── Section extractor ─────────────────────────────────────────────────────────

def _get_section(tex: str, name: str) -> str:
    """Return the body of the named section (between its heading and the next)."""
    pattern = rf'\\section\{{[^}}]*{re.escape(name)}[^}}]*\}}(.*?)(?=\\section\{{|\\end\{{document\}})'
    m = re.search(pattern, tex, re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else ""


def _get_section_span(tex: str, name: str) -> tuple[int, int] | None:
    """Return (start, end) byte offsets of a section's body in the full document."""
    pattern = rf'\\section\{{[^}}]*{re.escape(name)}[^}}]*\}}(.*?)(?=\\section\{{|\\end\{{document\}})'
    m = re.search(pattern, tex, re.DOTALL | re.IGNORECASE)
    if not m:
        return None
    return m.start(1), m.end(1)


# ── Section parsers ───────────────────────────────────────────────────────────

def _parse_summary(tex: str) -> str:
    m = re.search(
        r'\\section\{SUMMARY\}.*?\\begin\{onecolentry\}\s*(.*?)\s*\\end\{onecolentry\}',
        tex, re.DOTALL | re.IGNORECASE,
    )
    if m:
        return _strip_latex(m.group(1).strip())
    return ""


def _parse_skills(tex: str) -> dict[str, str]:
    section = _get_section(tex, "TECHNICAL SKILLS")
    skills: dict[str, str] = {}
    for entry_m in re.finditer(
        r'\\begin\{onecolentry\}(.*?)\\end\{onecolentry\}', section, re.DOTALL
    ):
        content = entry_m.group(1).strip()
        label_m = re.search(r'\\textbf\{([^}]+):\}', content)
        if label_m:
            label = label_m.group(1).strip()
            value = re.sub(r'\\textbf\{[^}]+:\}', '', content).strip()
            skills[label] = _strip_latex(value)
    return skills


def _parse_experience(tex: str) -> list[dict]:
    """
    Extract each experience entry (company, title, dates, location, bullets).
    Handles duplicate company names (two Value Labs roles) by preserving order.
    """
    section = _get_section(tex, "EXPERIENCE")
    if not section:
        return []

    jobs: list[dict] = []

    # Split at each \begin{twocolentry} with a non-empty argument
    chunks = re.split(r'(?=\\begin\{twocolentry\}\{[^\}])', section)

    for chunk in chunks:
        if '\\begin{twocolentry}' not in chunk:
            continue

        # Capture the second-column argument (supports one level of nested braces)
        arg_m = re.match(
            r'\\begin\{twocolentry\}\{((?:[^{}]|\{[^{}]*\})*)\}',
            chunk.strip(),
        )
        if not arg_m:
            continue

        second_col = arg_m.group(1)
        after_arg = chunk[arg_m.end():]

        # Body is between end of arg and \end{twocolentry}
        end_m = re.search(r'\\end\{twocolentry\}', after_arg)
        main_tex = after_arg[: end_m.start()].strip() if end_m else ""

        # Second column: [location, dates]
        sc_items = re.findall(r'\\textbf\{([^}]+)\}', second_col)
        location = sc_items[0].strip() if sc_items else ""
        dates = sc_items[1].strip() if len(sc_items) > 1 else ""
        if not dates and location and ('--' in location or 'Present' in location):
            dates, location = location, ""

        # Main content: company, title
        mc_items = re.findall(r'\\textbf\{([^}]+)\}', main_tex)
        company = mc_items[0].strip() if mc_items else ""
        title = mc_items[1].strip() if len(mc_items) > 1 else ""

        # Highlights block in this chunk
        hl_m = re.search(
            r'\\begin\{highlights\}(.*?)\\end\{highlights\}', chunk, re.DOTALL
        )
        bullets: list[str] = []
        if hl_m:
            items = re.findall(
                r'\\item\s+((?:(?!\\item|\\end\{).)+)', hl_m.group(1), re.DOTALL
            )
            bullets = [_strip_latex(b.strip()) for b in items if len(b.strip()) > 10]

        if company:
            jobs.append({
                "company": company,
                "title": title,
                "dates": dates,
                "location": location,
                "bullets": bullets,
            })

    return jobs


def _parse_projects(tex: str) -> list[dict]:
    section = _get_section(tex, "ACADEMIC PROJECTS")
    if not section:
        return []

    projects: list[dict] = []

    # Split at each project header block (\begin{onecolentry} with \textbf but no highlights)
    # Projects alternate: header-onecolentry → bullets-onecolentry → header → bullets ...
    header_re = re.compile(
        r'\\begin\{onecolentry\}\s*\\textbf\{([^}]+)\}(.*?)\\end\{onecolentry\}',
        re.DOTALL,
    )
    hl_re = re.compile(
        r'\\begin\{highlights\}(.*?)\\end\{highlights\}', re.DOTALL
    )

    all_headers = list(header_re.finditer(section))
    all_hl = list(hl_re.finditer(section))

    for i, hdr in enumerate(all_headers):
        name = hdr.group(1).strip()
        rest = hdr.group(2)
        tech_m = re.search(r'\\textit\{([^}]+)\}', rest)
        tech = tech_m.group(1).strip() if tech_m else ""

        bullets: list[str] = []
        if i < len(all_hl):
            items = re.findall(
                r'\\item\s+((?:(?!\\item|\\end\{).)+)', all_hl[i].group(1), re.DOTALL
            )
            bullets = [_strip_latex(b.strip()) for b in items if len(b.strip()) > 10]

        projects.append({"name": name, "tech_stack": tech, "bullets": bullets})

    return projects


def _parse_education(tex: str) -> list[dict]:
    section = _get_section(tex, "EDUCATION")
    # Return as raw LaTeX plain-text lines — education is read-only, just preserve it
    entries: list[dict] = []
    for m in re.finditer(r'\\textbf\{([^}]+)\}', section):
        entries.append({"text": m.group(1).strip()})
    return entries


def _parse_certifications(tex: str) -> list[str]:
    section = _get_section(tex, "CERTIFICATIONS")
    items = re.findall(
        r'\\item\s+((?:(?!\\item|\\end\{).)+)', section, re.DOTALL
    )
    return [_strip_latex(i.strip()) for i in items if len(i.strip()) > 5]


# ── Public parse entry point ──────────────────────────────────────────────────

def parse_resume(tex: str) -> dict:
    """
    Parse base_resume.tex into a structured dict.
    certifications is always read-only and never sent to the AI.
    """
    return {
        "summary":        _parse_summary(tex),
        "skills":         _parse_skills(tex),
        "experience":     _parse_experience(tex),
        "projects":       _parse_projects(tex),
        "education":      _parse_education(tex),
        "certifications": _parse_certifications(tex),
    }


# ── Injection ─────────────────────────────────────────────────────────────────

def _inject_summary(tex: str, new_summary: str) -> str:
    m = re.search(
        r'(\\section\{SUMMARY\}.*?\\begin\{onecolentry\}\s*)(.*?)(\s*\\end\{onecolentry\})',
        tex, re.DOTALL | re.IGNORECASE,
    )
    if not m:
        return tex
    return tex[: m.start(2)] + _latex_escape(new_summary) + tex[m.end(2):]


def _inject_experience_bullets(tex: str, exp_entries: list[dict]) -> str:
    """
    Replace each experience job's highlights block in document order.
    Position-based matching handles duplicate company names (two Value Labs roles).
    """
    span = _get_section_span(tex, "EXPERIENCE")
    if not span:
        return tex
    sec_start, sec_end = span
    sec_tex = tex[sec_start:sec_end]

    # Find all highlights blocks within the EXPERIENCE section
    hl_blocks = list(re.finditer(
        r'(\\begin\{highlights\})(.*?)(\\end\{highlights\})',
        sec_tex, re.DOTALL,
    ))

    if len(hl_blocks) != len(exp_entries):
        # Count mismatch: fall back to company-name matching for safety
        for entry in exp_entries:
            tex = _inject_by_company(tex, entry["company"], entry["bullets"])
        return tex

    # Process in reverse order so earlier block positions stay valid
    modified = sec_tex
    for i in range(len(hl_blocks) - 1, -1, -1):
        bm = hl_blocks[i]
        new_bullets = exp_entries[i].get("bullets", [])
        if not new_bullets:
            continue

        orig_inner = bm.group(2)
        indent_m = re.search(r'\n(\s+)\\item', orig_inner)
        item_indent = indent_m.group(1) if indent_m else '                '
        close_indent = item_indent[:-4] if len(item_indent) >= 4 else '            '

        new_inner = (
            '\n'
            + '\n'.join(f'{item_indent}\\item {_latex_escape(b)}' for b in new_bullets)
            + '\n'
            + close_indent
        )

        modified = modified[: bm.start(2)] + new_inner + modified[bm.end(2):]

    return tex[:sec_start] + modified + tex[sec_end:]


def _inject_by_company(tex: str, company: str, new_bullets: list[str]) -> str:
    """Fallback: find company's first highlights block by name and replace it."""
    pos = tex.find(f'\\textbf{{{company}}}')
    if pos == -1:
        return tex
    after = tex[pos:]
    bm = re.search(
        r'(\\begin\{highlights\})(.*?)(\\end\{highlights\})', after, re.DOTALL
    )
    if not bm:
        return tex
    orig_inner = bm.group(2)
    indent_m = re.search(r'\n(\s+)\\item', orig_inner)
    item_indent = indent_m.group(1) if indent_m else '                '
    close_indent = item_indent[:-4] if len(item_indent) >= 4 else '            '
    new_inner = (
        '\n'
        + '\n'.join(f'{item_indent}\\item {_latex_escape(b)}' for b in new_bullets)
        + '\n'
        + close_indent
    )
    start = pos + bm.start(2)
    end = pos + bm.end(2)
    return tex[:start] + new_inner + tex[end:]


def inject_tailored_json(original_tex: str, tailored: dict) -> str:
    """
    Inject AI-tailored summary and experience bullets back into the original LaTeX.
    Only paragraph/bullet text is replaced — all structure, spacing, and commands
    are preserved verbatim.
    """
    result = original_tex

    if tailored.get("summary"):
        result = _inject_summary(result, tailored["summary"])

    if tailored.get("experience"):
        result = _inject_experience_bullets(result, tailored["experience"])

    return result


def inject_skills(tex: str, skills: dict[str, str]) -> str:
    """Replace skill values in the TECHNICAL SKILLS section (category label → new value)."""
    result = tex
    for category, value in skills.items():
        pattern = re.compile(
            rf'(\\textbf\{{{re.escape(category)}:\}}\s*)([^\n\\]+)'
        )
        result = pattern.sub(lambda m: m.group(1) + _latex_escape(value), result)
    return result
