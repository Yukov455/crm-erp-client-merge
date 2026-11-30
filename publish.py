"""Fetch both sources and write the public JSON snapshot."""

import json
from pathlib import Path

from crm_merge.service import build_live_result, load_token

_OUTPUTS = (
    Path("docs/clients.json"),
    Path("public/clients.json"),
)


def main() -> None:
    payload = build_live_result(load_token())
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    for path in _OUTPUTS:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
