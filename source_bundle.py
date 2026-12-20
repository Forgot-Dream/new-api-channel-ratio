#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bundle only pinned Git objects and exact installer output, never a working folder."""
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

import patch

TREE = "180f04133416acc903d928553e007c3a572748bf"
VERSION = "v1.0.0-rc.53+channel-ratio.2"


def build(root):
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", "-C", root, *args])

    if git("rev-parse", "HEAD^{tree}").decode().strip() != TREE:
        raise ValueError("use the original pinned checkout, before committing changes")
    applied, changes = patch.plan(root, revert=True)
    if not applied:
        raise ValueError("apply patch.py first")
    data = {str(path.relative_to(root)): old for path, old, _ in changes}
    data["VERSION"] = VERSION.encode()
    allowed = set(data)
    changed = set(git("diff", "--name-only", "-z", "HEAD").decode().strip("\0").split("\0"))
    if changed - allowed:
        raise ValueError("additional local changes, provide a clean checkout")
    output = patch.checked_path(root, "web/public/new-api-channel-source.tar.gz")
    version = patch.checked_path(root, "VERSION")
    if version.read_bytes().strip() not in (b"", VERSION.encode()):
        raise ValueError("unexpected VERSION")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        archive = Path(tmp) / output.name
        with tarfile.open(fileobj=io.BytesIO(git("archive", "--format=tar", TREE))) as src, \
                tarfile.open(archive, "w:gz", compresslevel=5) as dst:
            for member in src:
                if member.name not in data and member.isfile():
                    dst.addfile(member, src.extractfile(member))
            for name, content in data.items():
                entry = tarfile.TarInfo(name)
                entry.size = len(content)
                dst.addfile(entry, io.BytesIO(content))
        version.write_bytes(data["VERSION"])
        archive.replace(output)
    print(output)


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve(strict=True))
