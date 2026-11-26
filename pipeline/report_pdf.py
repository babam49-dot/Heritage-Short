"""Render REPORT_DRAFT.md into a styled PDF at out/Heritage_Short_Report.pdf using Chrome/Edge headless."""

from __future__ import annotations

import subprocess
from pathlib import Path

from markdown_it import MarkdownIt

from pipeline.common import OUT_DIR, OUTPUTS_DIR, ROOT, ensure_dir


def find_browser() -> str:
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    raise RuntimeError("Neither Microsoft Edge nor Google Chrome was found for PDF export.")


def main() -> int:
    src_md = ROOT / "REPORT_DRAFT.md"
    if not src_md.exists():
        raise FileNotFoundError(f"Missing {src_md}")

    md_text = src_md.read_text(encoding="utf-8")
    md = MarkdownIt("commonmark").enable("table")
    body_html = md.render(md_text)

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Heritage Short Report — One Breath</title>
<style>
  @page {{ size: A4; margin: 18mm 16mm; }}
  body {{
    font-family: "Segoe UI", Arial, sans-serif;
    color: #1c1e21;
    line-height: 1.5;
    font-size: 11pt;
    max-width: 760px;
    margin: 0 auto;
  }}
  h1 {{ font-size: 20pt; border-bottom: 2px solid #2b4c5e; padding-bottom: 6px; color: #162a35; }}
  h2 {{ font-size: 14pt; margin-top: 20px; color: #2b4c5e; border-bottom: 1px solid #e1e4e8; padding-bottom: 3px; }}
  h3 {{ font-size: 11.5pt; margin-top: 14px; color: #333; }}
  blockquote {{
    border-left: 4px solid #d97706;
    background: #fffbeb;
    padding: 8px 12px;
    margin: 12px 0;
    color: #5c4310;
  }}
  code {{
    background: #f3f4f6;
    padding: 1px 4px;
    border-radius: 3px;
    font-family: Consolas, monospace;
    font-size: 9.5pt;
  }}
  table {{ border-collapse: collapse; width: 100%; margin: 10px 0; font-size: 9.5pt; }}
  th, td {{ border: 1px solid #d1d5db; padding: 6px 8px; text-align: left; }}
  th {{ background: #f3f4f6; }}
  ul, ol {{ padding-left: 20px; }}
  li {{ margin-bottom: 4px; }}
</style>
</head>
<body>
{body_html}
</body>
</html>
"""

    tmp_dir = ensure_dir(OUTPUTS_DIR / "tmp")
    html_path = tmp_dir / "report.html"
    html_path.write_text(html, encoding="utf-8")

    ensure_dir(OUT_DIR)
    pdf_path = OUT_DIR / "Heritage_Short_Report.pdf"
    browser = find_browser()

    subprocess.run(
        [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            html_path.resolve().as_uri(),
        ],
        check=True,
    )
    print(f"[report_pdf] Exported: {pdf_path} ({pdf_path.stat().st_size / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
