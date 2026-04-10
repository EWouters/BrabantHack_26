import os

def scan_targets(root, exts):
    hits = []
    for n in os.listdir(root):
        if any(n.lower().endswith(ext) for ext in exts):
            hits.append(os.path.join(root, n))
    return hits