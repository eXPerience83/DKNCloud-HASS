"""Export the reviewed uv archive checksum to GitHub Actions."""

import os
import re
import tomllib
from pathlib import Path


def main() -> None:
    if (os.uname().sysname, os.uname().machine) != ("Linux", "x86_64"):
        raise SystemExit("The uv checksum pin requires Linux x86_64")

    text = Path("pyproject.toml").read_text(encoding="utf-8")
    pin = re.search(
        r'^required-version = "==([0-9]+\.[0-9]+\.[0-9]+)"\n'
        r"^# uv-sha256: ([0-9a-f]{64})$",
        text,
        re.MULTILINE,
    )
    if (
        pin is None
        or text.count("uv-sha256:") != 1
        or tomllib.loads(text)["tool"]["uv"]["required-version"] != f"=={pin[1]}"
    ):
        raise SystemExit("Expected one valid uv SHA-256 pin next to required-version")

    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        output.write(f"sha256={pin[2]}\n")


if __name__ == "__main__":
    main()
