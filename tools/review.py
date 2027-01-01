"""Review drawings in a browser with `uv run python tools/review.py`."""

from __future__ import annotations

import argparse
import io
import json
import secrets
from base64 import b64encode
from datetime import date
from hashlib import sha256
from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from urllib.parse import parse_qs, urlencode, urlsplit

import numpy as np
from PIL import Image, ImageOps

from wetsvg import score
from wetsvg.project import Project
from wetsvg.sidecar import schema_errors, write_sidecar

PENDING = {"needs-review", "stale"}
DECISIONS = {"accept": "reviewed", "reject": "draft"}

STYLE = """
  :root { color-scheme: light; font-family: system-ui, sans-serif; color: #17241f;
          background: #f2f4f1; }
  * { box-sizing: border-box; }
  body { margin: 0; }
  main { max-width: 1540px; margin: auto; padding: 28px clamp(14px, 4vw, 56px); }
  header { display: flex; justify-content: space-between; align-items: baseline; gap: 12px;
           border-bottom: 1px solid #cbd4ce; padding-bottom: 14px; }
  header strong { font-size: 1rem; }
  h1 { font-size: clamp(1.45rem, 3vw, 2.25rem); margin: 20px 0 4px; }
  p { margin: 0; }
  .muted, figcaption, summary { color: #4a5d53; }
  .notice { margin-top: 16px; }
  .error { background: #fff1ee; border-left: 4px solid #9a3024; padding: 12px; }
  .panels { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px;
            margin: 18px 0 0; }
  figure { margin: 0; overflow: hidden; border: 1px solid #cbd4ce; border-radius: 8px;
           background: #fff; }
  figcaption { padding: 10px clamp(4px, 1vw, 14px); font-weight: 650; font-size: .9rem;
               border-bottom: 1px solid #e1e6e2; }
  .image { height: clamp(180px, 54vh, 640px); display: grid; place-items: center;
           padding: clamp(3px, 1.2vw, 16px); }
  img { width: 100%; height: 100%; min-width: 0; min-height: 0; object-fit: contain; }
  footer { display: flex; justify-content: space-between; align-items: center;
           flex-wrap: wrap; gap: 16px; margin-top: 16px; }
  form { display: flex; flex-wrap: wrap; gap: 8px; margin-left: auto; }
  button { font: inherit; font-weight: 650; padding: 10px 24px; min-height: 44px;
           border: 1px solid #aebcb3; border-radius: 6px; background: white;
           color: #81271d; cursor: pointer; }
  button[value="accept"] { background: #175c43; color: #fff; border-color: #175c43; }
  button:not(:disabled):hover { filter: brightness(.92); }
  button:disabled { opacity: .5; cursor: default; }
  :focus-visible { outline: 3px solid #1b6dbc; outline-offset: 3px; }
  .swatch { display: inline-block; width: .75em; height: .75em; margin-right: .25em;
            border-radius: 2px; background: #c31a67; }
  details { margin-top: 18px; max-width: 80ch; }
  details p { margin-top: 6px; }
  summary { cursor: pointer; }
"""


def queue(project: Project) -> list[Path]:
    ready = []
    for path in project.images.glob("*.json"):
        data = json.loads(path.read_bytes())
        if data["qa"]["review_status"] in PENDING and path.with_suffix(".svg").is_file():
            legal = data["legal"]
            ready.append((legal["law"], legal["sequence"], path))
    return [path for _, _, path in sorted(ready)]


def source_path(project: Project, data: dict) -> Path:
    path = (project.root / data["source"]["sources_path"]).resolve()
    if not path.is_relative_to(project.sources.resolve()):
        raise ValueError("The source path must be inside sources/.")
    return path


def revision(path: Path, raw: bytes, source: Path) -> str:
    """Detect edits or decisions made since this comparison was displayed."""
    try:
        raster = source.read_bytes()
    except FileNotFoundError:
        raster = b""
    parts = (raw, path.with_suffix(".svg").read_bytes(), raster)
    return sha256(b"".join(sha256(part).digest() for part in parts)).hexdigest()


def panels(path: Path, data: dict, source: Path, project: Project) -> tuple[str, str]:
    comparison = score.compare(path.with_suffix(".svg"), project)
    height, width = comparison.wrong.shape
    with Image.open(source) as image:
        raster = image.convert("RGBA")
    if crop := data["source"].get("crop"):
        x, y = crop["x"], crop["y"]
        raster = raster.crop((x, y, x + crop["width"], y + crop["height"]))
    raster = raster.resize((width, height), Image.Resampling.BOX)
    render = Image.fromarray((comparison.rgb * 255).round().astype(np.uint8))
    diff = Image.blend(
        ImageOps.grayscale(render).convert("RGB"), Image.new("RGB", render.size, "white"), 0.8
    )
    diff.paste("#c31a67", mask=Image.fromarray(comparison.wrong))
    images = []
    for label, image in (("Original", raster), ("SVG", render), ("Diff", diff)):
        output = io.BytesIO()
        image.save(output, format="PNG")
        src = b64encode(output.getvalue()).decode("ascii")
        images.append(
            f'<figure><figcaption>{label}</figcaption><div class="image">'
            f'<img src="data:image/png;base64,{src}" alt="{label} of {escape(path.stem)}">'
            "</div></figure>"
        )
    legend = (
        '<span class="swatch" aria-hidden="true"></span> Highlighted shape differences'
        if comparison.wrong.any()
        else "No shape differences above the comparison tolerance."
    )
    return '<div class="panels">' + "".join(images) + "</div>", legend


def page(body: str, remaining: int | None = None) -> str:
    count = "" if remaining is None else f'<span class="muted">{remaining} remaining</span>'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Drawing review · wetten-svg</title><style>{STYLE}</style></head>
<body><main><header><strong>Drawing review</strong>{count}</header>{body}</main></body></html>"""


def handler(project: Project, token: str) -> type[BaseHTTPRequestHandler]:
    save_lock = Lock()

    class ReviewHandler(BaseHTTPRequestHandler):
        @property
        def host(self) -> str:
            return f"127.0.0.1:{self.server.server_port}"

        def show(self, markup: str, status: HTTPStatus = HTTPStatus.OK) -> None:
            body = markup.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; img-src data:; "
                "style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def problem(self, message: str, status: HTTPStatus) -> None:
            self.show(
                page(
                    f'<p class="notice error">{escape(message)}</p>'
                    '<p class="notice"><a href="/">Back to the review queue</a></p>'
                ),
                status,
            )

        def do_GET(self) -> None:
            url = urlsplit(self.path)
            if self.headers.get("Host") != self.host or url.path != "/":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            query = parse_qs(url.query)
            try:
                pending = queue(project)
                result = query.get("result", [""])[0]
                message = {
                    "accept": "Accepted",
                    "reject": "Rejected and sent back to draft",
                }.get(result)
                notice = (
                    (
                        f'<p class="notice muted" role="status">{message} '
                        f"{escape(query.get('drawing', [''])[0])}.</p>"
                    )
                    if message
                    else ""
                )
                if not pending:
                    self.show(page(notice + "<h1>Review queue is empty</h1>", 0))
                    return
                self.show(page(notice + self.drawing(pending[0]), len(pending)))
            except (OSError, ValueError, KeyError) as exc:
                self.problem(str(exc), HTTPStatus.INTERNAL_SERVER_ERROR)

        def drawing(self, path: Path) -> str:
            raw = path.read_bytes()
            data = json.loads(raw)
            source = source_path(project, data)
            shown_revision = revision(path, raw, source)
            disabled = ""
            try:
                images, legend = panels(path, data, source, project)
            except (OSError, ValueError, RuntimeError) as exc:
                images = (
                    f'<p class="notice error">Could not render the comparison. '
                    f"{escape(str(exc))}</p>"
                )
                legend, disabled = "", " disabled"

            caption = data["legal"]["caption_nl"] or data["semantics"].get("meaning_nl") or ""
            waiver = data["qa"].get("fidelity_waiver")
            details = ""
            if waiver:
                details = (
                    f"<details><summary>Fidelity waiver</summary><p>{escape(waiver)}</p></details>"
                )
            return f"""
<h1>{escape(path.stem)}</h1>
<p class="muted" lang="nl">{escape(caption)}</p>
{images}
<footer><p class="muted">{legend}</p>
<form method="post">
  <input type="hidden" name="drawing" value="{escape(path.stem)}">
  <input type="hidden" name="revision" value="{shown_revision}">
  <input type="hidden" name="token" value="{token}">
  <button name="decision" value="reject">Reject</button>
  <button name="decision" value="accept"{disabled}>Accept</button>
</form></footer>{details}"""

        def do_POST(self) -> None:
            if (
                self.headers.get("Host") != self.host
                or self.headers.get("Origin") != f"http://{self.host}"
                or urlsplit(self.path).path != "/"
                or self.headers.get_content_type() != "application/x-www-form-urlencoded"
            ):
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 4096:
                    raise ValueError("Invalid form size.")
                fields = parse_qs(self.rfile.read(length).decode("utf-8"), max_num_fields=4)
                drawing, decision, shown_revision, submitted_token = (
                    fields[key][0] for key in ("drawing", "decision", "revision", "token")
                )
                if submitted_token != token or decision not in DECISIONS:
                    raise ValueError("Invalid review form.")
            except (KeyError, ValueError) as exc:
                self.problem(str(exc), HTTPStatus.BAD_REQUEST)
                return

            try:
                with save_lock:
                    path = next((path for path in queue(project) if path.stem == drawing), None)
                    saved = path is not None and self.save(path, decision, shown_revision)
                if not saved:
                    self.problem(
                        "The drawing changed. Open the queue to review it again.",
                        HTTPStatus.CONFLICT,
                    )
                    return
            except ValueError as exc:
                self.problem(str(exc), HTTPStatus.UNPROCESSABLE_ENTITY)
                return
            except OSError as exc:
                self.problem(
                    f"Could not save the decision. {exc}", HTTPStatus.INTERNAL_SERVER_ERROR
                )
                return

            self.send_response(HTTPStatus.SEE_OTHER)
            self.send_header("Location", "/?" + urlencode({"result": decision, "drawing": drawing}))
            self.end_headers()

        def save(self, path: Path, decision: str, shown_revision: str) -> bool:
            raw = path.read_bytes()
            data = json.loads(raw)
            if data["qa"]["review_status"] not in PENDING:
                return False
            source = source_path(project, data)
            if revision(path, raw, source) != shown_revision:
                return False
            data["qa"].update(review_status=DECISIONS[decision], updated=date.today().isoformat())
            if errors := schema_errors(data, project.sidecar_schema):
                raise ValueError("Could not save the decision. " + " ".join(errors))
            # Replace atomically so an interrupted save leaves a complete sidecar.
            with NamedTemporaryFile(dir=path.parent, delete=False) as file:
                temporary = Path(file.name)
            try:
                write_sidecar(temporary, data)
                temporary.chmod(path.stat().st_mode & 0o777)
                if revision(path, path.read_bytes(), source) != shown_revision:
                    return False
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
            return True

    return ReviewHandler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    project = Project.find(args.root)
    with ThreadingHTTPServer(
        ("127.0.0.1", args.port), handler(project, secrets.token_urlsafe(24))
    ) as server:
        print(f"Open http://127.0.0.1:{server.server_port}/ to review drawings.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
