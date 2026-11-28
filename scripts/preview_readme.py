"""Render README.md the way GitHub does and serve it locally.

Uses GitHub's Markdown API (via the authenticated `gh` CLI) and GitHub's
markdown CSS, so the preview matches the profile page closely without pushing.

Usage:
  python3 scripts/preview_readme.py [--port 8000] [--theme light|dark]
      Serve at http://localhost:8000/.preview/ (rebuilds on every page load).
  python3 scripts/preview_readme.py --screenshot out.png [--theme dark]
      Render once and save a screenshot with headless Chrome, no server.
"""

import argparse
import functools
import http.server
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / ".preview"

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<base href="../">
<title>README preview</title>
<link rel="stylesheet"
  href="https://cdnjs.cloudflare.com/ajax/libs/github-markdown-css/5.8.1/github-markdown-{theme}.min.css">
<style>
  body {{ margin: 0; background: {page_bg}; }}
  .box {{
    box-sizing: border-box; max-width: 896px; margin: 32px auto;
    border: 1px solid {border}; border-radius: 6px; padding: 24px;
  }}
</style>
</head>
<body>
<div class="box"><article class="markdown-body">{body}</article></div>
</body>
</html>
"""

THEMES = {
    "light": {"page_bg": "#ffffff", "border": "#d1d9e0"},
    "dark": {"page_bg": "#0d1117", "border": "#3d444d"},
}


def render(theme: str) -> None:
    payload = json.dumps({
        "text": (ROOT / "README.md").read_text(encoding="utf-8"),
        "mode": "markdown",
    })
    body = subprocess.run(
        ["gh", "api", "markdown", "--input", "-"],
        input=payload, capture_output=True, text=True, check=True,
    ).stdout
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / "index.html").write_text(
        TEMPLATE.format(theme=theme, body=body, **THEMES[theme]),
        encoding="utf-8",
    )


class Handler(http.server.SimpleHTTPRequestHandler):
    theme = "light"

    def do_GET(self) -> None:
        if self.path.split("?")[0] in ("/.preview/", "/.preview/index.html"):
            render(self.theme)
        super().do_GET()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--theme", choices=THEMES, default="light")
    parser.add_argument("--screenshot", type=Path, metavar="PNG")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=2000)
    args = parser.parse_args()

    if args.screenshot:
        render(args.theme)
        chrome = shutil.which("google-chrome") or shutil.which("chromium-browser")
        if not chrome:
            raise SystemExit("google-chrome or chromium-browser is required")
        subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
             f"--window-size={args.width},{args.height}",
             f"--screenshot={args.screenshot.resolve()}",
             (OUT_DIR / "index.html").as_uri()],
            check=True, capture_output=True,
        )
        print(f"Wrote {args.screenshot}")
        return

    Handler.theme = args.theme
    handler = functools.partial(Handler, directory=str(ROOT))
    url = f"http://localhost:{args.port}/.preview/"
    print(f"Serving README preview at {url}")
    http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler).serve_forever()


if __name__ == "__main__":
    main()
