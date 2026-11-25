"""Write submission/licences/THIRD_PARTY.md from the installed packages' own metadata.

Run from the repository root with the project's virtual environment:

    .venv\\Scripts\\python.exe scripts\\third_party.py

It lists every package the app needs at run time (everything requirements.txt
pulls in, dependencies of dependencies included), the development-only tools,
and the assets and programs that are not Python packages.
"""

from __future__ import annotations

import re
from datetime import date
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "submission" / "licences" / "THIRD_PARTY.md"

DEV_ONLY = {"pytest", "iniconfig", "pluggy", "pygments", "colorama", "packaging", "python-docx", "lxml"}

# licences that need a word of explanation next to GPL-3.0
NOTES = {
    "LGPL": "LGPL: allowed in a GPL-3.0 program; the library stays under its own licence and can be replaced.",
    "MPL": "MPL-2.0: file-level copyleft, compatible with GPL-3.0 (section 3.3 of the MPL).",
    "ZPL": "ZPL-2.1: a permissive licence the FSF lists as GPL-compatible.",
    "Zope": "ZPL-2.1: a permissive licence the FSF lists as GPL-compatible.",
    "Apache": "Apache-2.0: compatible with GPL-3.0 (not with GPL-2.0).",
    "PSF": "PSF: permissive, GPL-compatible.",
}


def _name(req: str) -> str:
    """Normalized distribution name (PEP 503): "charset_normalizer" == "charset-normalizer"."""
    raw = re.split(r"[\s\[<>=!~;(]", req.strip(), maxsplit=1)[0]
    return re.sub(r"[-_.]+", "-", raw).lower()


def _extras(req: str) -> set[str]:
    match = re.search(r"\[([^\]]+)\]", req.split(";", 1)[0])
    return {e.strip().lower() for e in match.group(1).split(",")} if match else set()


def requirement_lines() -> list[str]:
    lines = []
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            lines.append(line)
    return lines


def _wanted(req: str, extras: set[str]) -> bool:
    """Does this requirement apply here, with these extras asked for?"""
    if ";" not in req:
        return True
    from packaging.markers import Marker

    marker = Marker(req.split(";", 1)[1])
    try:
        return any(marker.evaluate({"extra": e}) for e in (extras or {""}))
    except Exception:
        return False


def closure(requirements: list[str]) -> set[str]:
    """Every installed distribution the given requirements pull in, extras and markers respected."""
    seen: set[str] = set()
    todo = [(_name(r), _extras(r)) for r in requirements]
    done_extras: set[tuple[str, frozenset]] = set()
    while todo:
        name, extras = todo.pop()
        key = (name, frozenset(extras))
        if key in done_extras:
            continue
        done_extras.add(key)
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        seen.add(name)
        for req in dist.requires or []:
            if _wanted(req, extras):
                todo.append((_name(req), _extras(req)))
    return seen


def licence_of(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    expression = meta.get("License-Expression")
    if expression:
        return expression.strip()
    classifiers = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    classifiers = [c for c in classifiers if c not in ("OSI Approved",)]
    if classifiers:
        return ", ".join(dict.fromkeys(classifiers))
    text = (meta.get("License") or "").strip()
    if text and len(text) < 80 and "\n" not in text:
        return text
    return "see the package's licence file"


def note_for(licence: str) -> str:
    for key, note in NOTES.items():
        if key.lower() in licence.lower():
            return note
    return ""


def row(name: str) -> tuple[str, str, str, str]:
    dist = metadata.distribution(name)
    licence = licence_of(dist)
    home = dist.metadata.get("Home-page") or ""
    if not home:
        for url in dist.metadata.get_all("Project-URL") or []:
            home = url.split(",", 1)[-1].strip()
            break
    return dist.metadata["Name"], dist.version, licence, home


def table(names: set[str]) -> list[str]:
    lines = ["| Package | Version | Licence | Project | Note |", "|---|---|---|---|---|"]
    for name, version, licence, home in sorted((row(n) for n in names), key=lambda r: r[0].lower()):
        lines.append(f"| {name} | {version} | {licence} | {home} | {note_for(licence)} |")
    return lines


def chart_js_version() -> str:
    path = ROOT / "app" / "static" / "vendor" / "chart.umd.js"
    match = re.search(r"Chart\.js v([0-9.]+)", path.read_text(encoding="utf-8", errors="ignore")[:2000])
    return match.group(1) if match else "?"


def main() -> None:
    lines_all = requirement_lines()
    test_tools = [r for r in lines_all if _name(r) in DEV_ONLY]
    runtime = closure([r for r in lines_all if _name(r) not in DEV_ONLY])
    dev = closure(test_tools) | {n for n in DEV_ONLY if _installed(n)}
    dev -= runtime


    lines = [
        "# Third-party software and licences / Чужд софтуер и лицензи",
        "",
        "> This is a technical list made from the installed packages' own metadata, not legal advice.",
        "> Това е технически списък, създаден от данните на инсталираните пакети, а не правен съвет.",
        "",
        f"Generated by `scripts/third_party.py` on {date.today().isoformat()}. Elix itself is under GPL-3.0 (see `LICENSE`).",
        "",
        "## Python packages used by the running app",
        "",
        "Everything `requirements.txt` installs, dependencies of dependencies included.",
        "",
        *table(runtime),
        "",
        "## Development-only tools (not needed to run the app)",
        "",
        *(table(dev) if dev else ["None installed."]),
        "",
        "## Files shipped in the repository",
        "",
        "| Asset | Version | Licence | Where | Note |",
        "|---|---|---|---|---|",
        f"| Chart.js | {chart_js_version()} | MIT | `app/static/vendor/chart.umd.js` (licence: `app/static/vendor/chart.LICENSE.md`) | Vendored, served from this server, no CDN. |",
        "| Interface icons | – | – | `app/templates/_icons.html` | Inline SVG paths. Several look the same as Feather / Lucide icons (MIT / ISC); if they were copied, keep the attribution. To be confirmed by the frontend authors. |",
        "| App icons | – | GPL-3.0 (Elix) | `app/static/img/icon.svg`, `icon-maskable.svg` | Made for Elix. |",
        "| Fonts | – | – | – | No font files are shipped; the pages use the system fonts of the device. |",
        "",
        "## Programs Elix runs next to it (not shipped)",
        "",
        "| Program | Licence | Role | Note |",
        "|---|---|---|---|",
        "| Python | PSF License | runs the app | Installed separately. |",
        "| PostgreSQL | PostgreSQL License (permissive, like MIT/BSD) | database | Installed separately; Elix connects over the network port. |",
        "| Ollama | MIT | runs the AI model locally | Installed separately; Elix talks to it over HTTP on this computer. |",
        "| Gemma 3 4B model (`gemma3:4b`) | Gemma Terms of Use (Google), not an open-source licence | the AI model | **Unusual terms**: use restrictions and a prohibited-use policy that pass on to anyone who redistributes the model. The model is not part of the Elix source and is not shipped with it; each user downloads it with `ollama pull`. Details: [MODEL.md](MODEL.md). |",
        "",
        "> Gemma is provided under and subject to the Gemma Terms of Use found at gemma.ai/resources/terms",
        "",
        "## Things to know",
        "",
        "- **psycopg (LGPL-3.0)**: the PostgreSQL driver. LGPL libraries may be used by a GPL-3.0 program; it is installed as a separate package and can be replaced.",
        "- **certifi (MPL-2.0)**: compatible with GPL-3.0; it is only a list of trusted certificates.",
        "- **Gemma model**: its terms are not a free-software licence. Elix's code stays GPL-3.0; the model is a separate download with its own terms.",
        "- Nothing in this list is GPL-incompatible as far as the metadata shows, apart from the model terms noted above, which apply to the model, not to Elix's code.",
        "",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(runtime)} runtime packages, {len(dev)} dev tools")


def _installed(name: str) -> bool:
    try:
        metadata.distribution(name)
        return True
    except metadata.PackageNotFoundError:
        return False


if __name__ == "__main__":
    main()
