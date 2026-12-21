"""Verify that Git preserves the exact bytes of a file list. Read-only on the project; works on any repo directory.

Modes:
  manifest  LIST OUT            write 'sha256  path' for every path in LIST (one per line), from the working tree
  staged    REPO MANIFEST       compare sha256 of each STAGED blob (git cat-file blob :path) with MANIFEST
  worktree  DIR MANIFEST        compare sha256 of the files in DIR (e.g. a fresh clone) with MANIFEST
Exit code 1 on any mismatch or missing file. Never modifies the repository or the index.
"""
import hashlib, subprocess, sys

sha = lambda b: hashlib.sha256(b).hexdigest()

def read_manifest(p):
    out = {}
    for ln in open(p, encoding="utf-8"):
        if ln.strip():
            h, path = ln.rstrip("\n").split("  ", 1); out[path] = h
    return out

def report(bad, n, what):
    print("%s: %d files checked, %d problems" % (what, n, len(bad)))
    for b in bad[:20]: print("  ", b)
    sys.exit(1 if bad else 0)

mode = sys.argv[1]
if mode == "manifest":
    paths = [l.strip() for l in open(sys.argv[2], encoding="utf-8") if l.strip()]
    with open(sys.argv[3], "w", encoding="utf-8", newline="\n") as f:
        for p in paths: f.write("%s  %s\n" % (sha(open(p, "rb").read()), p))
    print("wrote", len(paths), "hashes to", sys.argv[3])
elif mode == "staged":
    repo, man = sys.argv[2], read_manifest(sys.argv[3]); bad = []
    for path, h in man.items():
        r = subprocess.run(["git", "-C", repo, "cat-file", "blob", ":" + path], capture_output=True)
        if r.returncode: bad.append("not staged: " + path)
        elif sha(r.stdout) != h: bad.append("blob differs: " + path)
    report(bad, len(man), "staged blobs")
elif mode == "worktree":
    d, man = sys.argv[2], read_manifest(sys.argv[3]); bad = []
    for path, h in man.items():
        try: ok = sha(open(d + "/" + path, "rb").read()) == h
        except OSError: ok = False
        if not ok: bad.append("missing or differs: " + path)
    report(bad, len(man), "working tree")
