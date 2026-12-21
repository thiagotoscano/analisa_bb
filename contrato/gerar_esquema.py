"""Grava contrato/caso.schema.json. Rodar depois de mudar contrato/caso.py."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from contrato.caso import esquema  # noqa: E402

DESTINO = Path(__file__).with_name("caso.schema.json")


def texto() -> str:
    return json.dumps(esquema(), ensure_ascii=False, indent=2) + "\n"


if __name__ == "__main__":
    DESTINO.write_text(texto(), encoding="utf-8")
    print(f"Gravado {DESTINO}")
