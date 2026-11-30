"""Copy the live app into web/test/ so a new screen can be tried out safely.

The test copy is a plain duplicate: it serves from /test/ on the same server, so
relative paths (fonts, img, JSON data) keep working with no rewriting.

Run from the repository root:
    python -X utf8 tools/sync_test_copy.py
"""

import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'web')
DST = os.path.join(SRC, 'test')

# Only the notes for the agent and the release zips stay behind: the test copy
# needs the app itself, nothing more.
SKIP_DIRS = {'test', '__pycache__'}
SKIP_EXT = {'.zip', '.md'}


def copy_tree(src, dst):
    copied = 0
    for name in sorted(os.listdir(src)):
        if name in SKIP_DIRS:
            continue
        source = os.path.join(src, name)
        if os.path.isdir(source):
            copied += copy_tree(source, os.path.join(dst, name))
            continue
        if os.path.splitext(name)[1].lower() in SKIP_EXT:
            continue
        os.makedirs(dst, exist_ok=True)
        shutil.copy2(source, os.path.join(dst, name))
        copied += 1
    return copied


def main():
    if not os.path.isdir(SRC):
        sys.exit('web/ not found — run this from the repository root.')
    total = copy_tree(SRC, DST)
    print('test copy refreshed: %d files -> %s' % (total, DST))


if __name__ == '__main__':
    main()
