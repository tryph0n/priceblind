"""Builds the package, installs it in an empty environment away from the repository and starts the demo from there.

Run it with `uv run python tests/check_package.py`. The tests read the source folder, so they pass when the package
forgets a file. Here the page, `chat.js` and one recorded answer must come from the installed copy alone.
"""

import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*command: str | Path) -> None:
    subprocess.run(command, check=True)


def get(url: str, body: dict[str, str] | None = None) -> bytes:
    data = json.dumps(body).encode() if body else None
    headers = {"Content-Type": "application/json"} if body else {}
    with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=10) as response:
        return response.read()


def wait_for(address: str, demo: subprocess.Popen[bytes]) -> bytes:
    for _ in range(100):
        if demo.poll() is not None:
            sys.exit("The demo stopped at its start.")
        try:
            return get(address)
        except urllib.error.HTTPError as error:
            sys.exit(f"The demo answers {error.code} at {address}.")
        except OSError:
            time.sleep(0.2)
    sys.exit("The demo does not answer.")


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        run("uv", "build", "--quiet", "--out-dir", work / "dist", ROOT)
        wheel = next((work / "dist").glob("*.whl"))
        run("uv", "venv", "--quiet", "--python", sys.executable, work / "env")
        run("uv", "pip", "install", "--quiet", "--python", work / "env" / "bin" / "python", wheel)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        address = f"http://127.0.0.1:{port}/"
        demo = subprocess.Popen(
            [work / "env" / "bin" / "python", "-m", "priceblind", "demo", "--port", str(port)],
            cwd=work,
            stdout=subprocess.DEVNULL,
        )
        try:
            page = wait_for(address, demo)
            chat_box = get(address + "chat.js")
            question = json.loads(get(address + "settings"))["suggestions"][0]
            answer = json.loads(get(address + "ask", {"question": question}))
        finally:
            demo.terminate()
            demo.wait()
        assert b"<html" in page.lower(), "the demo page is not a page"
        assert chat_box, "chat.js is empty"
        assert answer, "the recorded answer is empty"
        print(f"The installed package gives the page, chat.js and an answer to {question!r}.")


if __name__ == "__main__":
    main()
