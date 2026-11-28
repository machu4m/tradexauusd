"""Render playbook/XAU_Regime_Playbook.md to a 2-page A4 PDF with headless Chromium."""
import os
import subprocess
import tempfile
from pathlib import Path
import markdown

CHROME = os.environ.get("CHROME", "/opt/pw-browsers/chromium-1243/chrome-linux64/chrome")

root = Path(__file__).resolve().parents[1]
md = (root / "playbook" / "XAU_Regime_Playbook.md").read_text()
body = markdown.markdown(md, extensions=["tables"])
css = """
@page { size: A4; margin: 11mm 12mm; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 9.6pt; line-height: 1.38; color: #111; }
h1 { font-size: 14pt; margin: 0 0 2px; border-bottom: 2px solid #b8860b; padding-bottom: 2px; }
h1 + p { color: #555; margin-top: 2px; }
h2 { font-size: 10.5pt; margin: 9px 0 3px; color: #7a5a00; }
table { border-collapse: collapse; width: 100%; margin: 3px 0 4px; font-size: inherit; }
th, td { border: 1px solid #ccc; padding: 2px 4px; text-align: left; vertical-align: top; }
th { background: #f3ead2; }
p, li { margin: 2px 0; } ul, ol { margin: 2px 0 2px 16px; padding: 0; }
"""
html = f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{body}</body></html>"
out = root / "playbook" / "XAU_Regime_Playbook.pdf"
with tempfile.TemporaryDirectory() as td:
    src = Path(td) / "playbook.html"
    src.write_text(html)
    subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={out}", src.as_uri()], check=True, capture_output=True)
print(out)
