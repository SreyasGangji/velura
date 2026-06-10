"""
Shared LaTeX text helpers used by both ai_service.py and resume_parser.py.
"""
import re


def strip_latex(text: str) -> str:
    """Convert LaTeX-formatted text to readable plain text."""
    # $\sim$ → ~ and \textasciitilde → ~
    text = re.sub(r'\$\\sim\$', '~', text)
    text = text.replace(r'\textasciitilde', '~')
    text = text.replace(r'\%', '%').replace(r'\&', '&').replace(r'\$', '$')
    # LaTeX en-dash (--) → hyphen so metrics like "25--30%" become "25-30%"
    text = text.replace('--', '-')
    text = re.sub(r'\\hrefWithoutArrow\{[^}]*\}\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\href\{[^}]*\}\{([^}]*)\}', r'\1', text)
    for cmd in ('textbf', 'textit', 'texttt', 'emph', 'small', 'large',
                'normalsize', 'footnotesize', 'textbar'):
        text = re.sub(rf'\\{cmd}\{{([^}}]*)\}}', r'\1', text)
    text = re.sub(r'\$[^$]*\$', '', text)
    text = re.sub(r'\\[a-zA-Z]+\*?\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\[a-zA-Z]+\*?', ' ', text)
    text = re.sub(r'[{}]', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def latex_escape(text: str) -> str:
    """Escape plain text for safe insertion as LaTeX content.
    Uses \\textasciitilde for ~ (original resume style).
    """
    text = re.sub(r'(?<!\\)%', r'\\%', text)
    text = re.sub(r'(?<!\\)&', r'\\&', text)
    # ~30 style → \textasciitilde30
    text = re.sub(r'~(\d)', r'\\textasciitilde\1', text)
    return text


def plain_to_latex(text: str) -> str:
    """Re-escape special chars for LaTeX. Uses $\\sim$ for ~ (ai_service style)."""
    text = re.sub(r'(?<!\\)%', r'\\%', text)
    text = re.sub(r'(?<!\\)&', r'\\&', text)
    # ~N → $\sim$N (metric patterns like ~30)
    text = re.sub(r'~(\d)', r'$\\sim$\1', text)
    return text
