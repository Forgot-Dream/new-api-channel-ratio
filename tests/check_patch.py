#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run against unmodified source. Only disposable test copies are edited."""
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch as mock_patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import patch


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def expect_error(f):
    try:
        f()
    except (ValueError, OSError):
        return
    raise RuntimeError("expected rejection")


def check(condition):
    if not condition:
        raise RuntimeError("patch state mismatch")


def test(source, root):
    for name in patch.HOOKS:
        (root / name).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source / name, root / name)
    original = snapshot(root)
    patch.apply(root, check=True)
    check(original == snapshot(root))
    patch.apply(root)
    modified = snapshot(root)
    check(original != modified)
    check("web/src/components/layout/components/footer.tsx" not in patch.HOOKS)
    about = (root / "web/src/features/about/index.tsx").read_text()
    check("href='/new-api-channel-source.tar.gz'" in about)
    check(about.count("<ProjectSource />") == 4)
    patch.apply(root)
    check(modified == snapshot(root))
    last = root / list(patch.EXTRA)[-1]
    last.write_bytes(last.read_bytes() + b"\n// local edit\n")
    edited = snapshot(root)
    expect_error(lambda: patch.apply(root, revert=True))
    check(edited == snapshot(root))
    last.write_bytes(modified[last.relative_to(root)])
    patch.apply(root, revert=True)
    patch.apply(root, revert=True)
    check(original == snapshot(root))

    # An interrupted write should restore all earlier files.
    real = patch.write

    def failing(path, old, data):
        if path == last:
            raise OSError("simulated write failure")
        real(path, old, data)

    with mock_patch.object(patch, "write", failing):
        expect_error(lambda: patch.apply(root))
    check(original == snapshot(root))

    target = root / list(patch.HOOKS)[-1]
    target.write_bytes(target.read_bytes() + b"// unrelated change\n")
    changed = snapshot(root)
    expect_error(lambda: patch.apply(root))
    check(changed == snapshot(root))
    target.write_bytes(original[target.relative_to(root)])
    last.symlink_to(target)
    expect_error(lambda: patch.apply(root))
    print("PASS dry run, repeat, revert, modified files, write failure, source drift, symlink")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(sys.argv[1]), Path(tmp))
