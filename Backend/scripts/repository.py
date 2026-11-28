"""Switch a cloned project's origin locally, without fetching or pushing."""

import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit


def set_repository(root, url):
    if any(c.isspace() or ord(c) < 32 for c in url):
        raise ValueError("Repository URL cannot contain whitespace")
    parsed = urlsplit(url)
    if url.startswith(("https://", "ssh://")):
        if not parsed.hostname or not parsed.path.strip("/") or parsed.password:
            raise ValueError("Use an HTTPS or SSH repository URL without embedded passwords")
        if parsed.scheme == "https" and parsed.username:
            raise ValueError("Use an HTTPS URL without embedded credentials")
        if parsed.query or parsed.fragment:
            raise ValueError("Repository URL cannot contain query parameters or fragments")
    elif not re.fullmatch(r"[\w.-]+@[\w.-]+:[\w./~-]+", url):
        raise ValueError("Use an HTTPS or SSH repository URL")

    def git(*args, check=True):
        return subprocess.run(
            ["git", "-C", str(root), *args], check=check, capture_output=True, text=True
        )

    result = git("rev-parse", "--show-toplevel", check=False)
    if result.returncode or Path(result.stdout.strip()).resolve() != Path(root).resolve():
        raise ValueError("The project root must be a Git checkout; clone the template first")
    remotes = git("remote").stdout.splitlines()
    if "origin" not in remotes:
        git("remote", "add", "origin", url)
    else:
        git("config", "--local", "--replace-all", "remote.origin.url", url)
        # Explicit push URLs otherwise continue sending pushes to the template.
        result = git("config", "--local", "--unset-all", "remote.origin.pushurl", check=False)
        if result.returncode not in (0, 5):
            raise ValueError("Could not clear origin's old push URL; inspect git remote -v")
