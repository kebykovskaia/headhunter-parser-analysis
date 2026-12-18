"""Запуск кнопкой Run в IDE или командой python main.py."""

import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.request import urlopen


def free_port():
    # Если уже работает Docker, порт 8501 может быть занят.
    for port in range(8501, 8521):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("Нет свободного порта с 8501 по 8520.")


def main():
    root = Path(__file__).resolve().parent
    port = free_port()
    url = f"http://127.0.0.1:{port}/"
    # Браузер открою самостоятельно, когда сервер будет готов.
    server = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            "hh_dashboard/app.py",
            "--server.address=127.0.0.1",
            f"--server.port={port}",
            "--server.headless=true",
            "--browser.gatherUsageStats=false",
        ],
        cwd=root,
    )
    try:
        for _ in range(120):
            if server.poll() is not None:
                raise SystemExit(server.returncode)
            try:
                with urlopen(url + "_stcore/health", timeout=1) as response:
                    if response.read() == b"ok":
                        break
            except OSError:
                pass
            time.sleep(0.25)
        else:
            raise SystemExit("Streamlit не ответил. Проверь установку зависимостей.")
        print("Открыть в браузере", url, flush=True)
        webbrowser.open(url)
        return server.wait()
    except KeyboardInterrupt:
        return 0
    finally:
        if server.poll() is None:
            server.terminate()
            server.wait()


if __name__ == "__main__":
    raise SystemExit(main())
