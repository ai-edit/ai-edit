#!/usr/bin/env python3
import sys

def parse_hunks(lines):
    hunks = []
    i = 0
    while i < len(lines):
        if lines[i].startswith('@@'):
            i += 1
            hunk = []
            while i < len(lines) and not lines[i].startswith('@@'):
                # skip file header lines if they slipped in
                if lines[i].startswith('---') or lines[i].startswith('+++'):
                    i += 1
                    continue
                hunk.append(lines[i].rstrip('\n'))
                i += 1
            hunks.append(hunk)
        else:
            i += 1
    return hunks

def apply_hunk_once(orig, hunk):
    n = len(orig)
    # Try each candidate start index
    for start in range(n):
        idx = start
        ok = True
        for entry in hunk:
            # determine diff-prefix
            if entry and entry[0] in ('-', '+', ' '):
                prefix = entry[0]
                content = entry[1:]
            else:
                prefix = ' '
                content = entry
            # For context or removed lines we must match original
            if prefix in (' ', '-'):
                if idx >= n or orig[idx].rstrip('\n') != content:
                    ok = False
                    break
                idx += 1
            # for '+' we don't consume original lines
        if ok:
            # Build new file by replaying the hunk
            cur = start
            new_block = []
            for entry in hunk:
                if entry and entry[0] in ('-', '+', ' '):
                    prefix = entry[0]
                    content = entry[1:]
                else:
                    prefix = ' '
                    content = entry
                if prefix == ' ':
                    new_block.append(orig[cur])
                    cur += 1
                elif prefix == '-':
                    cur += 1
                elif prefix == '+':
                    new_block.append(content + '\n')
            return orig[:start] + new_block + orig[cur:]
    raise RuntimeError("Could not find hunk location in original file (hunk likely mismatched).")

def main():
    if len(sys.argv) != 3:
        print("Usage: apply_hunks.py ORIGINAL_FILE HUNK_SNIPPET_FILE")
        sys.exit(2)
    orig_path = sys.argv[1]
    snippet_path = sys.argv[2]
    with open(orig_path, 'r', encoding='utf-8') as f:
        orig = f.readlines()
    with open(snippet_path, 'r', encoding='utf-8') as f:
        snippet_lines = f.readlines()
    hunks = parse_hunks(snippet_lines)
    out = orig
    for h in hunks:
        out = apply_hunk_once(out, h)
    out_path = orig_path + '.patched'
    with open(out_path, 'w', encoding='utf-8') as f:
        f.writelines(out)
    print(f"Wrote patched file to: {out_path}")

if __name__ == '__main__':
    main()
