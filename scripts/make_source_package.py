"""Build submission/Elix-source.zip: the committed source code, nothing else.

    python scripts/make_source_package.py

`git archive` packs only files that are committed, so .env, the database,
passwords, virtual environments and caches can never get in. The script then
checks the zip once more and refuses to keep it if anything secret-looking is
inside. Uncommitted changes are NOT included: commit first.
"""

from __future__ import annotations

import fnmatch
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "submission" / "Elix-source.zip"
REPO_URL = "https://github.com/GKEnev24/Elix"

# never allowed in the package, whatever git says
FORBIDDEN = [
    ".env", "*/.env", ".env.*", "*/.env.local",
    "*.db", "*.sqlite", "*.sqlite3", "*.dump",
    "*jury-accounts*", "instance/*",
    ".venv/*", "venv/*", "node_modules/*", "*/node_modules/*",
    "__pycache__/*", "*/__pycache__/*", "*.pyc",
    ".claude/*", "CLAUDE.md", "AGENTS.md",
]
ALLOWED = {".env.example"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def main() -> int:
    if git("status", "--porcelain", "--untracked-files=no"):
        print("Note: there are uncommitted changes; they are NOT in the package (git archive packs the last commit).")
    commit = git("rev-parse", "--short", "HEAD")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    subprocess.run(
        ["git", "archive", "--format=zip", f"--prefix=Elix/", "-o", str(OUT), "HEAD"],
        cwd=ROOT, check=True,
    )

    with zipfile.ZipFile(OUT) as archive:
        names = [n.removeprefix("Elix/") for n in archive.namelist()]
    bad = [
        n for n in names
        if n and n not in ALLOWED and any(fnmatch.fnmatch(n, pattern) for pattern in FORBIDDEN)
    ]
    if bad:
        OUT.unlink()
        print("Refused: these files must not be sent:\n  " + "\n  ".join(bad))
        return 1

    size = OUT.stat().st_size / 1024
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(names)} files, {size:.0f} KB) from commit {commit}.")
    print(f"Repository: {REPO_URL} (it must be public, or the jury invited, for them to open it).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
