#!/usr/bin/env python3
"""Compare the site online with the folder build. usage: online.py [FOLDER] [ADDRESS]

Each file must have the same bytes online, so nothing between the build and the reader adds a script or changes a text.
The check also wants the headers of the file _headers, the page for a wrong address, and the way from http to https.
"""

import http.client
import pathlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlsplit

TRIES = 10  # a new version needs some seconds until each server has it


def get(address, path):
    url = urlsplit(address)
    kind = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    line = kind(url.netloc, timeout=20)
    try:
        line.request("GET", quote(path), headers={"User-Agent": "online.py", "Cache-Control": "no-cache"})
        answer = line.getresponse()
        return answer.status, answer.headers, answer.read()
    finally:
        line.close()


def rules(text):
    """The lines of _headers: the start of a path and its headers."""
    out = []
    for line in text.splitlines():
        if line.startswith("/"):
            out.append((line.rstrip("*"), {}))
        elif line.strip():
            name, value = line.strip().split(": ", 1)
            out[-1][1][name] = value
    return out


def fault(address, path, status, data, wanted):
    for n in range(TRIES):
        if n:
            time.sleep(3)
        try:
            real, headers, body = get(address, path)
        except OSError as problem:
            found = str(problem)
            continue
        missing = [k for k, v in wanted.items() if headers.get(k) != v]
        found = (f"the status is {real} and not {status}" if real != status else
                 "the bytes are not the bytes of the build" if body != data else
                 f"the header {missing[0]} is {headers.get(missing[0])}" if missing else None)
        if not found:
            return None
    return f"{address}{path}: {found}"


def main(folder="build", address="https://language3.tamnd.com"):
    root = pathlib.Path(folder)
    lines = rules((root / "_headers").read_text(encoding="utf-8"))
    work = []
    for file in sorted(p for p in root.rglob("*") if p.is_file() and p.name != "_headers"):
        path, status = "/" + file.relative_to(root).as_posix().removesuffix("index.html"), 200
        if file.name == "404.html":
            path, status = path.removesuffix("404.html") + "no-such-page", 404
        wanted = {k: v for start, headers in lines if path.startswith(start) for k, v in headers.items()}
        work.append((path, status, file.read_bytes(), wanted if status == 200 else {}))
    with ThreadPoolExecutor(8) as pool:
        faults = [x for x in pool.map(lambda w: fault(address, *w), work) if x]
    status, headers, _ = get(address.replace("https://", "http://"), "/")
    if address.startswith("https://") and (status not in (301, 308) or headers.get("Location") != f"{address}/"):
        faults.append(f"http: the status is {status}, and the reader does not come to https")
    print("\n".join(faults) or f"online: {len(work)} files at {address} are the files of the build")
    return 1 if faults or not work else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
