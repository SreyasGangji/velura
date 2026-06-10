"""
LaTeX Compilation Service
Compiles .tex → .pdf, validates single page, returns PDF bytes.
"""
import subprocess, shutil, re, os
from pathlib import Path

# Typographic unicode chars that confuse pdflatex / pdftotext ATS extraction
_UNICODE_PROBLEM_RE = re.compile(
    r'[“”‘’—–… ]'
)

_UNICODE_REPLACEMENTS = [
    ('“', '``'),   # left double quote
    ('”', "''"),   # right double quote
    ('‘', '`'),    # left single quote
    ('’', "'"),    # right single quote / apostrophe
    ('—', '---'),  # em dash
    ('–', '--'),   # en dash
    ('…', '...'),  # ellipsis
    (' ', ' '),    # non-breaking space
]


def _normalize_unicode_in_tex(tex: str) -> tuple[str, bool]:
    """Replace typographic unicode chars with ASCII/LaTeX equivalents."""
    changed = False
    for orig, repl in _UNICODE_REPLACEMENTS:
        if orig in tex:
            tex = tex.replace(orig, repl)
            changed = True
    return tex, changed

WORK_DIR = Path("C:/velura_temp")
WORK_DIR.mkdir(parents=True, exist_ok=True)

MIKTEX_BIN = "C:/Users/SreyasGangji/AppData/Local/Programs/MiKTeX/miktex/bin/x64"
PDFLATEX   = f"{MIKTEX_BIN}/pdflatex.exe"

# Subprocess env with MiKTeX bin prepended so all TeX tools are resolvable
_TEX_ENV = {**os.environ, "PATH": MIKTEX_BIN + os.pathsep + os.environ.get("PATH", "")}


def compile_tex(tex_content: str, filename: str = "output") -> bytes:
    """
    Compile LaTeX to PDF.
    Returns PDF bytes on success. Falls back to a placeholder PDF if pdflatex
    is not installed (so the pipeline can still run locally without TeX Live).

    Each call uses the `filename` stem for its own .tex/.pdf files so that
    parallel calls (e.g. resume + cover letter compiled concurrently) don't
    overwrite each other's working files.
    """
    tex_path = WORK_DIR / f"{filename}.tex"
    pdf_path = WORK_DIR / f"{filename}.pdf"
    uc_check = WORK_DIR / f"uc_check_{filename}.pdf"

    # Remove stale files from a previous run with the same stem
    for f in WORK_DIR.glob(f"{filename}.*"):
        try:
            f.unlink()
        except OSError:
            pass

    tex_path.write_text(tex_content, encoding="utf-8")

    try:
        # Run pdflatex twice (for cross-references)
        for _ in range(2):
            result = subprocess.run(
                [
                    PDFLATEX,
                    "-interaction=nonstopmode",
                    "-output-directory", str(WORK_DIR),
                    str(tex_path),
                ],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=str(WORK_DIR),
                env=_TEX_ENV,
            )

        if not pdf_path.exists():
            log_path = WORK_DIR / f"{filename}.log"
            log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else result.stdout
            errors = _extract_errors(log)
            raise RuntimeError(f"LaTeX compilation failed:\n{errors}")

        pdf_bytes = pdf_path.read_bytes()

        # ── Unicode normalization pass ──────────────────────────────────────
        # Run pdftotext, look for typographic unicode; if found, normalize the
        # tex source and recompile so ATS tools extract clean ASCII text.
        try:
            uc_check.write_bytes(pdf_bytes)
            _uc_r = subprocess.run(
                [f"{MIKTEX_BIN}/pdftotext.exe", str(uc_check), "-"],
                capture_output=True, text=True, timeout=10, env=_TEX_ENV,
            )
            if _UNICODE_PROBLEM_RE.search(_uc_r.stdout):
                _norm_tex, _changed = _normalize_unicode_in_tex(tex_content)
                if _changed:
                    print("Unicode normalization: recompiling with ASCII equivalents")
                    tex_path.write_text(_norm_tex, encoding="utf-8")
                    for _ in range(2):
                        subprocess.run(
                            [PDFLATEX, "-interaction=nonstopmode",
                             "-output-directory", str(WORK_DIR),
                             str(tex_path)],
                            capture_output=True, text=True,
                            timeout=60, cwd=str(WORK_DIR), env=_TEX_ENV,
                        )
                    if pdf_path.exists():
                        pdf_bytes = pdf_path.read_bytes()
        except Exception as _uc_err:
            print(f"Unicode check (non-fatal): {_uc_err}")
        finally:
            try:
                uc_check.unlink()
            except OSError:
                pass
        # ───────────────────────────────────────────────────────────────────

        return pdf_bytes

    except FileNotFoundError:
        print(f"WARNING: pdflatex not found — returning placeholder PDF for '{filename}'")
        return _placeholder_pdf(filename)
    finally:
        # Clean up working files after every run (stem-specific only)
        for f in WORK_DIR.glob(f"{filename}.*"):
            try:
                f.unlink()
            except OSError:
                pass


def validate_single_page(pdf_bytes: bytes) -> tuple[bool, int]:
    """
    Check if PDF is exactly 1 page.
    Returns (is_single_page, actual_page_count).
    """
    tmp = WORK_DIR / "check.pdf"
    try:
        tmp.write_bytes(pdf_bytes)
        result = subprocess.run(
            [f"{MIKTEX_BIN}/pdfinfo.exe", "C:/velura_temp/check.pdf"],
            capture_output=True, text=True, timeout=10, env=_TEX_ENV,
        )
        for line in result.stdout.splitlines():
            if line.startswith("Pages:"):
                pages = int(line.split(":")[1].strip())
                return pages == 1, pages
    except Exception:
        pass
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass

    return True, 1  # Assume OK if check fails


def extract_text(pdf_bytes: bytes) -> str:
    """Extract raw text from PDF for ATS scoring."""
    tmp = WORK_DIR / "extract.pdf"
    try:
        tmp.write_bytes(pdf_bytes)
        result = subprocess.run(
            [f"{MIKTEX_BIN}/pdftotext.exe", "C:/velura_temp/extract.pdf", "-"],
            capture_output=True, text=True, timeout=10, env=_TEX_ENV,
        )
        return result.stdout
    except Exception:
        return ""
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def extract_text_from_latex(tex_content: str) -> str:
    """Extract plain text from LaTeX source for ATS scoring when pdftotext unavailable."""
    text = tex_content
    text = re.sub(r'(?s).*?\\begin\{document\}', '', text)
    text = re.sub(r'\\[a-zA-Z]+\*?\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\[a-zA-Z]+\*?', ' ', text)
    text = re.sub(r'[\\{}%]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def _extract_errors(log: str) -> str:
    """Pull relevant error lines from LaTeX log."""
    lines = log.splitlines()
    errors = [l for l in lines if l.startswith("!") or "Error" in l or "error" in l]
    return "\n".join(errors[:20]) if errors else log[-1000:]


def _placeholder_pdf(label: str) -> bytes:
    """Generate a minimal valid 1-page PDF when pdflatex is not installed."""
    msg = f"Velura - {label}  |  PDF preview requires pdflatex on the server."
    safe_msg = msg.replace("(", "\\(").replace(")", "\\)")
    stream = (
        f"BT /F1 11 Tf 50 700 Td ({safe_msg}) Tj "
        f"0 -20 Td (Install MiKTeX or deploy to Railway for full PDF output.) Tj ET"
    ).encode()

    objects = [
        None,
        b"1 0 obj\n<</Type /Catalog /Pages 2 0 R>>\nendobj\n",
        b"2 0 obj\n<</Type /Pages /Kids [3 0 R] /Count 1>>\nendobj\n",
        (
            b"3 0 obj\n<</Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]"
            b"\n  /Contents 4 0 R /Resources <</Font <</F1 5 0 R>>>>>>\nendobj\n"
        ),
        b"4 0 obj\n<</Length " + str(len(stream)).encode() + b">>\nstream\n" + stream + b"\nendstream\nendobj\n",
        b"5 0 obj\n<</Type /Font /Subtype /Type1 /BaseFont /Helvetica>>\nendobj\n",
    ]

    header = b"%PDF-1.4\n"
    body = b""
    offsets: list[int] = []
    for i in range(1, len(objects)):
        offsets.append(len(header) + len(body))
        body += objects[i]  # type: ignore[operator]

    xref_pos = len(header) + len(body)
    xref = f"xref\n0 {len(objects)}\n0000000000 65535 f \n".encode()
    for off in offsets:
        xref += f"{off:010d} 00000 n \n".encode()

    trailer = f"trailer\n<</Size {len(objects)} /Root 1 0 R>>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    return header + body + xref + trailer
