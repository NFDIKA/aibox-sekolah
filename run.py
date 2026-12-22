"""Menjalankan AI Box: python run.py [--lan] [--port 8000]"""

import argparse

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Menjalankan AI Box")
    parser.add_argument("--lan", action="store_true", help="izinkan perangkat lain di jaringan mengakses")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--dev", action="store_true", help="muat ulang otomatis saat kode berubah")
    options = parser.parse_args()
    host = "0.0.0.0" if options.lan else "127.0.0.1"
    print(f"Buka http://localhost:{options.port} di browser. Tekan Ctrl+C untuk berhenti.")
    uvicorn.run("app.main:app", host=host, port=options.port, reload=options.dev)


if __name__ == "__main__":
    main()
