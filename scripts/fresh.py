#!/usr/bin/env python3
"""Say if the site online has the newest books and lessons. usage: fresh.py [ADDRESS]

The build writes the names of its two releases into the file releases.json. The script compares them with the newest
releases on GitHub, and it writes `old=true` or `old=false` for the next step of the workflow refresh.yml.
"""

import json
import os
import sys
import urllib.error
import urllib.request

REPOSITORIES = {"handbook": "language3-handbook", "app": "language3-app"}


def ask(address, method="GET"):
    request = urllib.request.Request(address, method=method, headers={"User-Agent": "curl/8", "Cache-Control": "no-cache"})
    return urllib.request.urlopen(request, timeout=30)


def main(address="https://language3.tamnd.com"):
    try:
        with ask(f"{address}/releases.json") as answer:
            online = json.load(answer)
    except urllib.error.HTTPError as problem:
        if problem.code != 404:
            raise
        online = {}  # a site from before this file
    old = False
    for name, repository in REPOSITORIES.items():
        with ask(f"https://github.com/tamnd/{repository}/releases/latest", "HEAD") as answer:
            new = answer.url.rsplit("/", 1)[1]
        print(f"fresh: {repository}: the site has {online.get(name)}, and the newest release is {new}")
        old |= online.get(name) != new
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
            file.write(f"old={'true' if old else 'false'}\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
