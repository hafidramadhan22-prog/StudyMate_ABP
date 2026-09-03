"""
Bridge between the Hermes plugin and our lecturer logic.

The Hermes plugin runs inside Hermes's own virtualenv, which does not have sqlalchemy
or any of our dependencies, and never will: coupling our requirements to their venv
would break on the next `hermes update`. So the plugin does not import our code at
all. It runs this file with OUR interpreter and reads JSON back.

The cost is one process spawn per lecturer message, a couple of hundred milliseconds.
At the volume of a sidang period that is free, and the isolation is worth far more.

Input:  one JSON argument, {"telegram_id": int, "teks": str}
Output: one JSON line, {"teks": str, "ditangani": bool, "tombol": [[str]]?}
Never exits non-zero for a handled failure: the plugin must be able to fall through.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> None:
    try:
        masuk = json.loads(sys.argv[1]) if len(sys.argv) > 1 else json.load(sys.stdin)
        from app.dosen_bot import tangani
        r = tangani(int(masuk["telegram_id"]), masuk.get("teks") or "")
        print(json.dumps(r.sebagai_dict()))
    except Exception as e:
        # Fall through rather than swallow: a broken bridge must not silence the bot.
        print(json.dumps({"teks": "", "ditangani": False, "error": f"{type(e).__name__}: {e}"}))


if __name__ == "__main__":
    main()
