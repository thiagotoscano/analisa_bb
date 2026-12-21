"""
python -m portal  -> abre o portal de pareceres nesta máquina.

Fica em http://127.0.0.1:8601 até fechar a janela (ou Ctrl+C).
"""

from __future__ import annotations

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from portal import servidor  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Portal de pareceres, só nesta máquina")
    parser.add_argument("--porta", type=int, default=servidor.PORTA)
    parser.add_argument("--sem-navegador", action="store_true")
    args = parser.parse_args()

    try:
        http = servidor.criar(porta=args.porta)
    except OSError:
        print(f"A porta {args.porta} está ocupada. O portal já está aberto?")
        print(f"Tente http://127.0.0.1:{args.porta} ou use --porta 8602.")
        return 1

    endereco = f"http://127.0.0.1:{http.server_address[1]}"
    print(f"Portal de pareceres em {endereco}")
    print("As análises ficam em portal_dados/, com dados de cliente: não copie a pasta.")
    print("Para fechar, feche esta janela ou aperte Ctrl+C.")

    if not args.sem_navegador:
        threading.Timer(0.8, webbrowser.open, args=(endereco,)).start()

    try:
        http.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        http.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
