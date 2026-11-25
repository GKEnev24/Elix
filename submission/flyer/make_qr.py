"""Makes qr.svg for the flyer. A development-only tool, not part of the app.

    pip install segno          (in any throwaway environment)
    python make_qr.py https://your-address

Without an address it draws a placeholder code that leads to example.org,
so the layout can be checked before the hosting is decided.
"""

import sys
from pathlib import Path

import segno

url = sys.argv[1] if len(sys.argv) > 1 else "https://example.org/elix"
qr = segno.make(url, error="m")
out = Path(__file__).with_name("qr.svg")
qr.save(out, scale=8, border=1, dark="#25234a")
print(f"{out.name} -> {url}")
