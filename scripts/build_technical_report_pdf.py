"""Build an academic print-ready A4 HTML and PDF from reports/TECHNICAL_REPORT.md.

Uses only Python standard library plus local headless Chrome/Edge so zero extra
packages are added to the locked virtual environment. All PNG figures are embedded
as base64 data URIs and all math expressions are rendered as offline HTML/CSS
without external CDN requests.
"""
from __future__ import annotations

import argparse
import base64
import html
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MD = ROOT / "reports" / "TECHNICAL_REPORT.md"
DEFAULT_HTML = ROOT / "reports" / "TECHNICAL_REPORT.html"
DEFAULT_PDF = ROOT / "reports" / "TECHNICAL_REPORT.pdf"
CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]


def _find_browser() -> Path:
    for candidate in CHROME_CANDIDATES:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("No local Chrome or Edge binary found for PDF rendering.")


def _render_display_math(latex: str) -> str:
    expr = latex.strip()
    if r"\delta_{ij}^k" in expr and r"\frac" in expr:
        return (
            '<div class="math-display" role="math" aria-label="Gower distance formula">'
            '<i>d</i>(<i>x</i><span class="math-sub"><i>i</i></span>,&nbsp;<i>x</i><span class="math-sub"><i>j</i></span>)'
            '&nbsp;=&nbsp;'
            '<span class="math-frac">'
            '<span class="math-num">'
            '<span class="math-sum"><span class="math-lim"><i>m</i></span>'
            '<span class="math-sigma">&sum;</span>'
            '<span class="math-lim"><i>k</i>=1</span></span>'
            '&nbsp;<i>&delta;</i><span class="math-ss"><sup><i>k</i></sup><sub><i>ij</i></sub></span>'
            '&thinsp;<i>d</i><span class="math-ss"><sup><i>k</i></sup><sub><i>ij</i></sub></span>'
            '(<i>x</i><span class="math-sub"><i>ik</i></span>,&nbsp;<i>x</i><span class="math-sub"><i>jk</i></span>)'
            '</span>'
            '<span class="math-den">'
            '<span class="math-sum"><span class="math-lim"><i>m</i></span>'
            '<span class="math-sigma">&sum;</span>'
            '<span class="math-lim"><i>k</i>=1</span></span>'
            '&nbsp;<i>&delta;</i><span class="math-ss"><sup><i>k</i></sup><sub><i>ij</i></sub></span>'
            '</span>'
            '</span>'
            '</div>'
        )
    escaped = html.escape(expr)
    return f'<div class="math-display">{escaped}</div>'


def _render_inline_math(latex: str) -> str:
    s = latex.strip()
    # Replace exact known LaTeX constructs cleanly for offline serif math typography.
    replacements = [
        (r"\{,\}", ","),
        (r"{,}", ","),
        (r"\log(1 + x)", "log(1 + <i>x</i>)"),
        (r"\log(1+x)", "log(1 + <i>x</i>)"),
        (r"\dots", "&hellip;"),
        (r"\in", "&isin;"),
        (r"\cap", "&cap;"),
        (r"\cup", "&cup;"),
        (r"\times", "&times;"),
        (r"\approx", "&asymp;"),
        (r"\le", "&le;"),
        (r"\ge", "&ge;"),
        (r"\delta", "&delta;"),
        (r"\{", "{"),
        (r"\}", "}"),
        (r"\,", "&thinsp;"),
        (r"\\_", "_"),
    ]
    for old, new in replacements:
        s = s.replace(old, new)

    # Specific clean formulas
    if re.fullmatch(r"Q_1\s*=\s*6,5000", s):
        return '<span class="math-inline"><i>Q</i><sub>1</sub>&nbsp;=&nbsp;6,5000</span>'
    if re.fullmatch(r"Q_3\s*=\s*18,3333", s):
        return '<span class="math-inline"><i>Q</i><sub>3</sub>&nbsp;=&nbsp;18,3333</span>'
    if "IQR = 36,0833" in s:
        return '<span class="math-inline"><i>Q</i><sub>3</sub>&nbsp;+&nbsp;1,5&nbsp;&times;&nbsp;IQR&nbsp;=&nbsp;36,0833</span>'
    if s == "J(A, B) = |A &cap; B| / |A &cup; B|" or s == "J(A,B) = |A &cap; B| / |A &cup; B|":
        return '<span class="math-inline"><i>J</i>(<i>A</i>,&thinsp;<i>B</i>)&nbsp;=&nbsp;|<i>A</i>&nbsp;&cap;&nbsp;<i>B</i>|&nbsp;/&nbsp;|<i>A</i>&nbsp;&cup;&nbsp;<i>B</i>|</span>'
    if s == "k &isin; {2,&hellip;,6}":
        return '<span class="math-inline"><i>k</i>&nbsp;&isin;&nbsp;{2,&thinsp;&hellip;,&thinsp;6}</span>'
    if s == "d_{ij}^k":
        return '<span class="math-inline"><i>d</i><span class="math-ss"><sup><i>k</i></sup><sub><i>ij</i></sub></span></span>'
    if s == "&delta;_{ij}^k":
        return '<span class="math-inline"><i>&delta;</i><span class="math-ss"><sup><i>k</i></sup><sub><i>ij</i></sub></span></span>'

    # General subscripted single variables like L_1, L_2, J = 0,2356, k=3, n=509
    s = re.sub(r"\b([A-Za-z])_([0-9A-Za-z]+)\b", r"<i>\1</i><sub>\2</sub>", s)
    # Italicize standalone Latin single-letter variables outside HTML tags/entities
    tokens = re.split(r"(<[^>]+>|&[a-zA-Z]+;)", s)
    out = []
    for tok in tokens:
        if tok.startswith("<") or (tok.startswith("&") and tok.endswith(";")):
            out.append(tok)
        else:
            tok = re.sub(r"\b([kJnLmABx])\b", r"<i>\1</i>", tok)
            tok = re.sub(r"\s*=\s*", "&nbsp;=&nbsp;", tok)
            out.append(tok)
    return f'<span class="math-inline">{"".join(out)}</span>'


def _embed_image(base_dir: Path, rel_path: str) -> str:
    img_path = (base_dir / rel_path).resolve()
    if not img_path.is_file():
        return ""
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _format_inline(text: str, base_dir: Path, is_table_cell: bool = False) -> str:
    placeholders: dict[str, str] = {}
    counter = 0

    def stash(html_fragment: str) -> str:
        nonlocal counter
        key = f"\x00PH{counter}\x00"
        counter += 1
        placeholders[key] = html_fragment
        return key

    # Inline math $...$
    def repl_math(m: re.Match[str]) -> str:
        return stash(_render_inline_math(m.group(1)))

    text = re.sub(r"\$([^$\n]+)\$", repl_math, text)

    # Inline code first so $ or * inside backticks are preserved verbatim
    def repl_code(m: re.Match[str]) -> str:
        code_txt = html.escape(m.group(1))
        return stash(f'<span class="field-name">{code_txt}</span>')

    text = re.sub(r"`([^`]+)`", repl_code, text)

    # Markdown links [label](target)
    def repl_link(m: re.Match[str]) -> str:
        label_raw = m.group(1)
        target = m.group(2).strip()
        label_html = _format_inline(label_raw, base_dir, is_table_cell=is_table_cell)
        if target.startswith(("http://", "https://")):
            return stash(
                f'<a class="ext-link" href="{html.escape(target, quote=True)}">{label_html}</a>'
            )
        # Local file reference: subtle scholarly citation style (no loud blue underline)
        return stash(f'<span class="file-ref">{label_html}</span>')

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, text)

    # Escape remaining plain text
    text = html.escape(text)

    # Bare https URLs
    text = re.sub(
        r"(https?://[^\s<>]+)",
        lambda m: (
            f'<a class="ext-link" href="{m.group(1)}">{m.group(1).rstrip(".,;")}</a>'
            + (m.group(1)[len(m.group(1).rstrip(".,;")):])
        ),
        text,
    )

    # Strong+italic, bold, italic
    text = re.sub(r"\*\*\*([^*]+)\*\*\*", r"<strong><em>\1</em></strong>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)

    # Avoid loose gaps around parentheses/punctuation inside code spans
    text = text.replace("\n", " ")

    # Restore stashed tokens (may be nested from link labels)
    for _ in range(4):
        if "\x00PH" not in text:
            break
        for key, val in placeholders.items():
            text = text.replace(key, val)
    return text


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _parse_alignments(sep_line: str) -> list[str]:
    cells = _split_table_row(sep_line)
    aligns = []
    for c in cells:
        c = c.strip()
        if c.startswith(":") and c.endswith(":"):
            aligns.append("center")
        elif c.endswith(":"):
            aligns.append("right")
        else:
            aligns.append("left")
    return aligns


def convert_markdown(md_path: Path) -> tuple[str, str]:
    raw = md_path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    base_dir = md_path.parent

    title = "Báo cáo kỹ thuật"
    subtitle = ""
    meta_items: list[str] = []
    body_parts: list[str] = []

    i = 0
    n = len(lines)
    in_title_block = True
    in_abstract = False
    abstract_parts: list[str] = []
    fig_counter = 0

    def flush_abstract() -> None:
        nonlocal in_abstract, abstract_parts
        if in_abstract and abstract_parts:
            body_parts.append(
                '<section class="abstract-box" aria-label="Tóm tắt">'
                '<h2 class="abstract-heading">Tóm tắt</h2>'
                + "\n".join(abstract_parts)
                + "</section>"
            )
        in_abstract = False
        abstract_parts = []

    def emit(fragment: str) -> None:
        if in_abstract:
            abstract_parts.append(fragment)
        else:
            body_parts.append(fragment)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Horizontal rule
        if re.fullmatch(r"-{3,}", stripped):
            if in_title_block:
                in_title_block = False
                header_html = [
                    '<header class="paper-header">',
                    '<div class="journal-kicker">Báo cáo kỹ thuật</div>',
                    f"<h1>{html.escape(title)}</h1>",
                ]
                if subtitle:
                    header_html.append(f'<p class="paper-subtitle">{html.escape(subtitle)}</p>')
                if meta_items:
                    header_html.append('<dl class="paper-meta">')
                    for item in meta_items:
                        m = re.match(r"\*\*([^*]+?)(?::)?\*\*:?\s*(.*)", item)
                        if m:
                            k = html.escape(m.group(1).rstrip(":"))
                            v = _format_inline(m.group(2), base_dir)
                            header_html.append(f"<div><dt>{k}</dt><dd>{v}</dd></div>")
                        else:
                            header_html.append(f"<div><dd>{_format_inline(item, base_dir)}</dd></div>")
                    header_html.append("</dl>")
                header_html.append("</header>")
                body_parts.append("\n".join(header_html))
            elif in_abstract:
                flush_abstract()
            i += 1
            continue

        # H1 title
        if stripped.startswith("# ") and in_title_block:
            title = stripped[2:].strip()
            i += 1
            continue

        # Metadata bullets or subtitle before first ---
        if in_title_block:
            if stripped.startswith("- "):
                meta_items.append(stripped[2:].strip())
            else:
                subtitle = stripped if not subtitle else f"{subtitle} {stripped}"
            i += 1
            continue

        # H2 headings
        if stripped.startswith("## "):
            in_title_block = False
            heading_txt = stripped[3:].strip()
            if heading_txt in {"Tóm tắt", "Tóm tắt cấu trúc"}:
                in_abstract = True
                abstract_parts = []
            else:
                flush_abstract()
                if heading_txt == "Tài liệu tham khảo":
                    emit(f'<h2 class="sec-h2 refs-heading">{_format_inline(heading_txt, base_dir)}</h2>')
                else:
                    emit(f'<h2 class="sec-h2">{_format_inline(heading_txt, base_dir)}</h2>')
            i += 1
            continue

        # H3 headings
        if stripped.startswith("### "):
            heading_txt = stripped[4:].strip()
            emit(f'<h3 class="sec-h3">{_format_inline(heading_txt, base_dir)}</h3>')
            i += 1
            continue

        # Display math $$...$$
        if stripped.startswith("$$"):
            math_lines = [stripped[2:]]
            if stripped.endswith("$$") and len(stripped) > 4:
                expr = stripped[2:-2]
            else:
                i += 1
                while i < n and not lines[i].strip().endswith("$$"):
                    math_lines.append(lines[i])
                    i += 1
                if i < n:
                    math_lines.append(lines[i].strip()[:-2])
                expr = "\n".join(math_lines)
            emit(_render_display_math(expr))
            i += 1
            continue

        # Standalone image ![alt](path)
        img_match = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
        if img_match:
            fig_counter += 1
            alt_raw = img_match.group(1).strip()
            rel = img_match.group(2).strip()
            uri = _embed_image(base_dir, rel)
            if uri:
                emit(
                    f'<figure class="paper-fig">'
                    f'<img src="{uri}" alt="{html.escape(alt_raw, quote=True)}">'
                    f'<figcaption><strong>Hình {fig_counter}.</strong> {html.escape(alt_raw)}</figcaption>'
                    f"</figure>"
                )
            i += 1
            continue

        # Markdown table
        if (
            stripped.startswith("|")
            and i + 1 < n
            and re.fullmatch(r"\|?[\s:\-|]+\|?", lines[i + 1].strip())
            and "-" in lines[i + 1]
        ):
            headers = _split_table_row(stripped)
            aligns = _parse_alignments(lines[i + 1])
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(_split_table_row(lines[i]))
                i += 1
            col_count = len(headers)
            cls = "booktabs"
            if col_count >= 9:
                cls += " tbl-dense"
            elif col_count >= 7:
                cls += " tbl-compact"
            thead_cells = []
            for idx, h in enumerate(headers):
                al = aligns[idx] if idx < len(aligns) else "left"
                thead_cells.append(f'<th class="al-{al}">{_format_inline(h, base_dir, True)}</th>')
            tbody_rows = []
            for r in rows:
                tds = []
                for idx in range(col_count):
                    val = r[idx] if idx < len(r) else ""
                    al = aligns[idx] if idx < len(aligns) else "left"
                    tds.append(f'<td class="al-{al}">{_format_inline(val, base_dir, True)}</td>')
                tbody_rows.append("<tr>" + "".join(tds) + "</tr>")
            emit(
                f'<div class="tbl-block"><table class="{cls}">'
                f'<thead><tr>{"".join(thead_cells)}</tr></thead>'
                f'<tbody>{"".join(tbody_rows)}</tbody>'
                f"</table></div>"
            )
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                item_txt = re.sub(r"^\d+\.\s+", "", lines[i].strip())
                items.append(f"<li>{_format_inline(item_txt, base_dir)}</li>")
                i += 1
            is_refs = bool(body_parts and "refs-heading" in body_parts[-1])
            ol_cls = "paper-refs" if is_refs else "paper-list"
            emit(f'<ol class="{ol_cls}">' + "".join(items) + "</ol>")
            continue

        # Unordered list
        if stripped.startswith("- "):
            items = []
            while i < n and lines[i].strip().startswith("- "):
                item_txt = lines[i].strip()[2:].strip()
                items.append(f"<li>{_format_inline(item_txt, base_dir)}</li>")
                i += 1
            emit('<ul class="paper-list">' + "".join(items) + "</ul>")
            continue

        # Paragraph (accumulate consecutive plain lines)
        para_lines = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith(("#", "- ", "$$", "|", "---", "!["))
                or re.match(r"^\d+\.\s+", nxt)
            ):
                break
            para_lines.append(nxt)
            i += 1
        para_text = " ".join(para_lines)
        para_cls = "paper-note" if para_text.startswith("*Chú ý kỹ thuật:*") else "paper-p"
        emit(f'<p class="{para_cls}">{_format_inline(para_text, base_dir)}</p>')

    flush_abstract()
    return title, "\n".join(body_parts)


def build_html_document(title: str, body_html: str) -> str:
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 18mm 16mm 18mm 16mm;
    @top-left {{
      content: "Báo cáo kỹ thuật — Phân tầng rủi ro, tái nhập viện và thời gian nằm viện";
      font-family: "Cambria", "Times New Roman", serif;
      font-size: 7.4pt;
      font-style: italic;
      color: #6B7280;
    }}
    @top-right {{
      content: none;
    }}
    @bottom-left {{
      content: none;
    }}
    @bottom-right {{
      content: "Trang " counter(page) " / " counter(pages);
      font-family: "Cambria", "Times New Roman", serif;
      font-size: 8pt;
      font-variant-numeric: tabular-nums;
      color: #3F3F46;
    }}
  }}
  @page :first {{
    margin-top: 15mm;
    @top-left {{ content: none; }}
    @top-right {{ content: none; }}
  }}

  :root {{
    --ink: #18181B;
    --ink-soft: #3F3F46;
    --muted: #52525B;
    --rule: #D4D4D8;
    --rule-light: #E4E4E7;
    --paper-tint: #FAF9F6;
    --accent: #0F4C44;
    --font-serif: "Cambria", "Times New Roman", serif;
    --font-sans: "Segoe UI", "Calibri", Arial, sans-serif;
    --font-mono: "Consolas", "Courier New", monospace;
  }}

  * {{ box-sizing: border-box; }}

  body {{
    margin: 0 auto;
    max-width: 180mm;
    background: #FFFFFF;
    color: var(--ink);
    font-family: var(--font-serif);
    font-size: 9.5pt;
    line-height: 1.46;
    font-kerning: normal;
    text-rendering: optimizeLegibility;
  }}

  /* Screen preview comfort */
  @media screen {{
    html {{ background: #F1F0EC; padding: 24px 0; }}
    body {{
      padding: 20mm 16mm;
      max-width: 210mm;
      box-shadow: 0 2px 18px rgba(0, 0, 0, 0.08);
    }}
  }}

  .paper-header {{
    margin-bottom: 11pt;
    padding-bottom: 9pt;
    border-bottom: 1.6pt solid var(--ink);
  }}
  .journal-kicker {{
    font-family: var(--font-sans);
    font-size: 7.4pt;
    font-weight: 700;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 6pt;
  }}
  .paper-header h1 {{
    font-family: var(--font-sans);
    font-size: 15.6pt;
    line-height: 1.24;
    font-weight: 700;
    letter-spacing: -0.015em;
    color: var(--ink);
    margin: 0 0 6pt;
  }}
  .paper-subtitle {{
    font-family: var(--font-serif);
    font-size: 10.2pt;
    font-style: italic;
    color: var(--ink-soft);
    margin: 0;
  }}
  .paper-meta {{
    margin: 0;
    padding-top: 6pt;
    border-top: 0.6pt solid var(--rule);
    display: grid;
    gap: 3pt;
    font-family: var(--font-sans);
    font-size: 7.8pt;
    line-height: 1.42;
    color: var(--ink-soft);
  }}
  .paper-meta > div {{
    display: grid;
    grid-template-columns: 44mm 1fr;
    gap: 6pt;
  }}
  .paper-meta dt {{
    font-weight: 700;
    color: var(--ink);
  }}
  .paper-meta dd {{
    margin: 0;
    overflow-wrap: anywhere;
  }}

  .abstract-box {{
    background: var(--paper-tint);
    border-top: 1.1pt solid var(--ink);
    border-bottom: 0.8pt solid var(--ink);
    padding: 8.5pt 11pt 7pt;
    margin: 0 0 13pt;
  }}
  .abstract-heading {{
    font-family: var(--font-sans);
    font-size: 8.4pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--accent);
    margin: 0 0 5pt;
  }}
  .abstract-box .paper-p {{
    font-size: 9pt;
    line-height: 1.48;
    margin: 0 0 5pt;
    text-align: left;
  }}
  .abstract-box .paper-p:last-child {{
    margin-bottom: 0;
  }}

  h2.sec-h2 {{
    font-family: var(--font-sans);
    font-size: 11.8pt;
    line-height: 1.28;
    font-weight: 700;
    color: var(--ink);
    margin: 15pt 0 5.5pt;
    padding-bottom: 2.5pt;
    border-bottom: 0.8pt solid var(--ink);
    break-after: avoid;
    page-break-after: avoid;
  }}
  h3.sec-h3 {{
    font-family: var(--font-sans);
    font-size: 9.8pt;
    line-height: 1.3;
    font-weight: 700;
    color: var(--accent);
    margin: 10.5pt 0 3.5pt;
    break-after: avoid;
    page-break-after: avoid;
  }}

  p.paper-p {{
    margin: 0 0 5.5pt;
    text-align: left;
    orphans: 3;
    widows: 3;
  }}
  p.paper-note {{
    margin: 4pt 0 6.5pt;
    padding-left: 8pt;
    border-left: 1.5pt solid var(--accent);
    font-size: 9pt;
    line-height: 1.45;
    color: var(--ink-soft);
    orphans: 3;
    widows: 3;
  }}

  ul.paper-list, ol.paper-list {{
    margin: 2pt 0 6.5pt;
    padding-left: 16pt;
  }}
  ul.paper-list li, ol.paper-list li {{
    margin: 0 0 3.2pt;
    text-align: left;
    orphans: 2;
    widows: 2;
  }}
  ol.paper-refs {{
    margin: 3pt 0 0;
    padding-left: 15pt;
    font-size: 8.5pt;
    line-height: 1.44;
    color: var(--ink-soft);
  }}
  ol.paper-refs li {{
    margin: 0 0 2.8pt;
    overflow-wrap: anywhere;
  }}

  .field-name {{
    font-family: var(--font-serif);
    font-style: italic;
    color: var(--ink);
  }}
  /* Inline code without noisy grey boxes (LaTeX \texttt style) */
  code.code-inline {{
    font-family: var(--font-mono);
    font-size: 8.5pt;
    color: #18181B;
    background: transparent;
  }}
  code.code-long {{
    font-family: var(--font-mono);
    font-size: 7.5pt;
    color: #18181B;
    background: transparent;
    overflow-wrap: anywhere;
  }}

  .file-ref {{
    color: var(--ink-soft);
    font-style: normal;
  }}
  a.ext-link {{
    color: var(--accent);
    text-decoration: none;
    overflow-wrap: anywhere;
  }}
  a.ext-link:hover {{
    text-decoration: underline;
  }}

  /* Offline vector HTML/CSS math */
  .math-inline {{
    font-family: var(--font-serif);
    font-size: 9.8pt;
    white-space: nowrap;
  }}
  .math-display {{
    margin: 8pt 0;
    padding: 5pt 0;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: var(--font-serif);
    font-size: 10.6pt;
    break-inside: avoid;
  }}
  .math-frac {{
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    vertical-align: middle;
    margin: 0 2pt;
  }}
  .math-sigma {{
    font-size: 13.5pt;
    line-height: 1.0;
    margin: 0.5pt 0;
  }}
  .math-sum {{
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    line-height: 0.92;
    margin-right: 3pt;
  }}
  .math-num {{
    padding: 1pt 6pt 3.5pt;
    border-bottom: 0.7pt solid var(--ink);
    display: inline-flex;
    align-items: center;
  }}
  .math-den {{
    padding: 3.5pt 6pt 1pt;
    display: inline-flex;
    align-items: center;
  }}
  .math-lim {{
    font-size: 6.8pt;
    line-height: 1.0;
  }}
  .math-sub {{
    font-size: 7.2pt;
    vertical-align: -0.25em;
    line-height: 0;
  }}
  .math-ss {{
    display: inline-flex;
    flex-direction: column;
    align-items: flex-start;
    vertical-align: middle;
    line-height: 0.92;
    margin-left: 0.5pt;
  }}
  .math-ss sup, .math-ss sub {{
    font-size: 6.8pt;
    line-height: 0.95;
    position: static;
    vertical-align: baseline;
  }}

  /* LaTeX booktabs tables — zero vertical lines */
  .tbl-block {{
    margin: 7.5pt 0 9pt;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  table.booktabs {{
    width: 100%;
    border-collapse: collapse;
    font-family: var(--font-sans);
    font-size: 7.9pt;
    line-height: 1.32;
    font-variant-numeric: tabular-nums;
    border-top: 1.1pt solid var(--ink);
    border-bottom: 1.1pt solid var(--ink);
  }}
  table.booktabs.tbl-compact {{
    font-size: 7.45pt;
  }}
  table.booktabs.tbl-dense {{
    font-size: 6.95pt;
  }}
  table.booktabs thead {{
    display: table-header-group;
  }}
  table.booktabs tr {{
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  table.booktabs th {{
    font-weight: 700;
    color: var(--ink);
    padding: 4.2pt 4.5pt;
    border-bottom: 0.65pt solid var(--ink);
    vertical-align: bottom;
    background: #FFFFFF;
  }}
  table.booktabs td {{
    padding: 3.3pt 4.5pt;
    border-bottom: 0.35pt solid var(--rule-light);
    color: var(--ink);
    vertical-align: top;
  }}
  table.booktabs tbody tr:last-child td {{
    border-bottom: 0;
  }}
  table.booktabs th.al-left, table.booktabs td.al-left {{ text-align: left; }}
  table.booktabs th.al-right, table.booktabs td.al-right {{ text-align: right; white-space: nowrap; }}
  table.booktabs th.al-center, table.booktabs td.al-center {{ text-align: center; }}
  table.booktabs code.code-inline {{
    font-size: 7.2pt;
  }}
  table.booktabs.tbl-dense code.code-inline {{
    font-size: 6.6pt;
  }}

  /* Embedded Figures */
  figure.paper-fig {{
    margin: 8.5pt 0 9.5pt;
    padding: 0;
    break-inside: avoid;
    page-break-inside: avoid;
    text-align: center;
  }}
  figure.paper-fig img {{
    display: block;
    max-width: 100%;
    max-height: 70mm;
    width: auto;
    height: auto;
    margin: 0 auto;
    object-fit: contain;
    border: 0.5pt solid var(--rule-light);
    padding: 2pt;
    background: #FFFFFF;
  }}
  figure.paper-fig figcaption {{
    margin-top: 3.5pt;
    font-family: var(--font-sans);
    font-size: 7.8pt;
    color: var(--muted);
    line-height: 1.35;
  }}
  figure.paper-fig figcaption strong {{
    color: var(--ink);
  }}
</style>
</head>
<body>
{body_html}
</body>
</html>
"""


def render_pdf(html_path: Path, pdf_path: Path) -> None:
    browser = _find_browser()
    profile_dir = ROOT / "artifacts" / "cache" / "chrome_pdf_profile"
    if profile_dir.exists():
        shutil.rmtree(profile_dir, ignore_errors=True)
    profile_dir.mkdir(parents=True, exist_ok=True)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    file_url = html_path.resolve().as_uri()
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        f"--user-data-dir={profile_dir}",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path.resolve()}",
        file_url,
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0 or not pdf_path.is_file() or pdf_path.stat().st_size == 0:
            raise RuntimeError(
                f"Browser PDF export failed (rc={proc.returncode}): {proc.stderr or proc.stdout}"
            )
    finally:
        shutil.rmtree(profile_dir, ignore_errors=True)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_MD)
    parser.add_argument("--html", type=Path, default=DEFAULT_HTML)
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    args = parser.parse_args()

    title, body_html = convert_markdown(args.input.resolve())
    # Ensure no raw LaTeX dollar markers leaked into visible body HTML
    leftover_dollars = re.findall(r"\$[^$\n]+\$", body_html)
    if leftover_dollars:
        raise ValueError(f"Unrendered LaTeX math found: {leftover_dollars[:5]}")

    full_html = build_html_document(title, body_html)
    args.html.parent.mkdir(parents=True, exist_ok=True)
    args.html.write_text(full_html, encoding="utf-8")
    render_pdf(args.html, args.pdf)
    print(f"HTML: {args.html} ({args.html.stat().st_size / 1024:.1f} KiB)")
    print(f"PDF:  {args.pdf} ({args.pdf.stat().st_size / 1024:.1f} KiB)")


if __name__ == "__main__":
    main()
