#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Apply or reverse the channel pricing extension on a separate New API tree."""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile
import frontend


HERE = Path(__file__).resolve().parent
VERSION = "v1.0.0-rc.53"
UPSTREAM = "0143253591179419b6a1a374ee8e350018dd6c66"
MARK = "// Modified 2026-12-20 by Forgot-Dream: per-channel group pricing.\n"
# Insertions only, after the given original line. No upstream source is bundled.
HOOKS = {
    "model/option.go": (
        "01a007d0fd68f605fb51c2778e7104b433eeb931fa481f0d3851fe1f9023cf03",
        {
            10: '\t"github.com/QuantumNous/new-api/pkg/channelratio"\n',
            161: "\tcommon.OptionMap[channelratio.Option] = channelratio.DefaultJSON()\n",
            239: "\tif key == channelratio.Option {\n"
                 "\t\t_, err := channelratio.ParseOption(value)\n\t\treturn err\n\t}\n",
            291: "\tif key == channelratio.Option {\n"
                 "\t\treturn UpdateOptionsBulk(map[string]string{key: value})\n\t}\n",
            397: "\tif key == channelratio.Option {\n"
                 "\t\tif err := channelratio.Replace(value); err != nil {\n"
                 "\t\t\treturn err\n\t\t}\n\t}\n",
        },
    ),
    "main.go": (
        "4370da0b89be8cbcfdb327a7bca75cb7f27131b90b61efba950baf602f74263c",
        {
            25: '\t"github.com/QuantumNous/new-api/pkg/channelratio"\n',
            330: "\tif err := channelratio.Load(); err != nil {\n\t\treturn err\n\t}\n",
        },
    ),
    "relay/common/relay_info.go": (
        "9c95a786c7a8e6ba188654ad50581693b3e27bef269fdce8274dbb731fa1aad9",
        {180: "\n\tChannelRateMatched    bool\n\tChannelRateInputUnits float64\n"},
    ),
    "relay/helper/price.go": (
        "ee1b6fc28c948d4196e922630638f3a2aaf0f1689a631f9acdb9408eea39925d",
        {
            74: "\tgroupRatioInfo = initialChannelRate(c, info, groupRatioInfo)\n",
            98: "\t\tinfo.ChannelRateInputUnits = preConsumedTokens\n",
        },
    ),
    "controller/relay.go": (
        "9f31c97e75ab9469c926be889792cb4187ab20d0d6cd1af1fef68af37b239dc5",
        {334: "\tif rateErr := helper.RetryChannelRate(c, info, channel.Id); rateErr != nil {\n"
              "\t\treturn nil, rateErr\n\t}\n"},
    ),
    "relay/responses_websocket.go": (
        "ddb3955564ed901fdb1a60c487e435ce60e967397ffbfac92a9a3aa2f4b4df55",
        {343: "\t\t\t\tif rateErr := helper.RetryChannelRate(c, info, channel.Id); rateErr != nil {\n"
              "\t\t\t\t\treturn rateErr\n\t\t\t\t}\n"},
    ),
}
HOOKS.update(frontend.HOOKS)
EXTRA = {
    frontend.EDITOR: "overlay/channel-ratio-editor.tsx",
    "pkg/channelratio/rules.go": "channelratio/rules.go",
    "pkg/channelratio/rules_test.go": "channelratio/rules_test.go",
    "pkg/channelratio/LICENSE": "LICENSE",
    "relay/helper/channel_ratio.go": "overlay/channel_ratio.go.in",
    "relay/helper/channel_ratio_test.go": "overlay/channel_ratio_test.go.in",
}


def checked_path(root, name):
    path = root / name
    if path.resolve() != path or path.is_symlink():
        raise ValueError(f"refusing link in {name}")
    if path.exists() and not path.is_file():
        raise ValueError(f"expected a file at {name}")
    return path


def transform(data, digest, hooks, name):
    """Recognize both exact states and reject all other source revisions."""
    lines = data.splitlines(keepends=True)
    if name.endswith(".json"):
        applied = hooks[2].encode() in data
        additions = hooks
    else:
        applied = data.startswith(MARK.encode())
        additions = {0: MARK, **hooks}
    if applied:
        for pos, text in additions.items():
            block = text.encode().splitlines(keepends=True)
            if lines[pos:pos + len(block)] != block:
                raise ValueError(f"modified insertion in {name}")
            del lines[pos:pos + len(block)]
    plain = b"".join(lines)
    if hashlib.sha256(plain).hexdigest() != digest:
        raise ValueError(f"unexpected contents in {name}, expected {VERSION}")
    for pos, text in sorted(additions.items(), reverse=True):
        lines.insert(pos, text.encode())
    return applied, plain, b"".join(lines)


def plan(root, revert):
    changes = []
    states = set()
    for name, (digest, hooks) in HOOKS.items():
        path = checked_path(root, name)
        old = path.read_bytes()
        applied, plain, patched = transform(old, digest, hooks, name)
        states.add(applied)
        changes.append((path, old, plain if revert else patched))
    for name, src in EXTRA.items():
        path = checked_path(root, name)
        content = (HERE / src).read_bytes()
        old = path.read_bytes() if path.exists() else None
        if old is not None and old != content:
            raise ValueError(f"will not replace locally edited file {name}")
        states.add(old is not None)
        changes.append((path, old, None if revert else content))
    if len(states) != 1:
        raise ValueError("partially patched tree, retry using a clean upstream checkout")
    return states.pop(), [(p, a, b) for p, a, b in changes if a != b]


def write(path, expected, data):
    if (path.read_bytes() if path.exists() else None) != expected:
        raise ValueError(f"file changed during patching: {path}")
    if data is None:
        path.unlink()
        return
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), mode)
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def apply(root, check=False, revert=False):
    root = root.resolve(strict=True)
    applied, changes = plan(root, revert)
    if check or not changes:
        return "already applied" if applied else "compatible, unmodified"
    done = []
    try:
        for path, old, new in changes:
            write(path, old, new)
            done.append((path, new, old))
    except BaseException:
        for args in reversed(done):
            write(*args)
        raise
    return "reverted" if revert else "applied"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help=f"New API source, verified with {VERSION}")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="validate without writing")
    mode.add_argument("--revert", action="store_true", help="undo matching changes")
    args = parser.parse_args()
    try:
        print(apply(args.source, args.check, args.revert))
    except (OSError, ValueError) as exc:
        print(f"Cannot patch: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
