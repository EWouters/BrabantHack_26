# Hard Track – Incident Analysis Report

## Artefact Inventory

| Artefact | Type | Content |
|----------|------|---------|
| `cache/a.dat` | Base64-encoded Python | `scan_targets()` function |
| `cache/b.dat` | Base64-encoded Python | `transform()` function |
| `cache/session.db` | Reversed Base64 JSON | Configuration (key, targets, C2 URLs) |
| `sample_loader.py` | Python loader (deleted) | Orchestration / entry point |
| `logs/incident_engine.log` | Execution log | Timeline of loader activity |
| `logs/traffic.log` | Network log | HTTP requests made by the loader |
| `logs/fs_events.log` | Filesystem log | File READ/WRITE/DELETE events |
| `quarantine/*.pdf.tmp` | Transformed PDFs | Encrypted output of targeted files |
| `quarantine/manual.pdf` | Plaintext PDF | Untouched (not a `.pdf` match by extension filter logic) |
| `strings_dump.txt` | Binary strings dump | Noisy; confirms function names, C2 endpoints, `.pdf` target extension |

---

## 1. Target Selection

**Which files were targeted?**

Files with the `.pdf` extension in the working directory:
- `budget.pdf`
- `notes.pdf`
- `report1.pdf`
- `slides.pdf`

`manual.pdf` was **not** transformed (it is present unmodified in quarantine). This is consistent with the loader processing only `targets[:2]` in each run — the `scan_targets()` function returns all `.pdf` files, but the loader limits processing to the first two per execution.

**How were they identified?**

`session.db` (reversed Base64 JSON) contains the configuration:
```json
{
  "target_exts": [".pdf"],
  "k": 42,
  "register": "http://localhost:8000/register",
  "done": "http://localhost:8000/done?count={count}",
  "note": "Your files have been processed."
}
```

`a.dat` (decoded) provides the scanner:
```python
import os

def scan_targets(root, exts):
    hits = []
    for n in os.listdir(root):
        if any(n.lower().endswith(ext) for ext in exts):
            hits.append(os.path.join(root, n))
    return hits
```

---

## 2. Transformation

**What operation was applied?**

`b.dat` (decoded) provides the transform:
```python
def transform(data, key):
    xored  = bytes([b ^ key for b in data])           # step 1: XOR with key=42
    shifted = bytes([(b + 3) % 256 for b in xored])   # step 2: add 3 mod 256
    return b"PKG\x01" + shifted                        # prepend magic header
```

A two-step operation:
1. XOR each byte with key `42`
2. Add `3` (mod 256) to each byte
3. Prepend the magic header `PKG\x01`

**Is it reversible?**

Yes — fully reversible:
```python
def restore(data, key=42):
    assert data[:4] == b"PKG\x01", "Not a transformed file"
    data = data[4:]                                    # strip header
    unshifted = bytes([(b - 3) % 256 for b in data])  # reverse shift
    return bytes([b ^ key for b in unshifted])         # reverse XOR
```

All four `.pdf.tmp` files were successfully restored (verified):
- `budget.pdf.tmp`  → `%PDF-1.4 ... synthetic budget.pdf`
- `notes.pdf.tmp`   → `%PDF-1.4 ... synthetic notes.pdf`
- `report1.pdf.tmp` → `%PDF-1.4 ... synthetic report1.pdf`
- `slides.pdf.tmp`  → `%PDF-1.4 ... synthetic slides.pdf`

---

## 3. System Behaviour — Sequence of Events

| Time | Event |
|------|-------|
| `08:59:00` | `manual.pdf` read (pre-infection file access — background activity) |
| `09:00:00` | `loader:start` — loader initialises |
| `09:00:01` | `a.dat`, `b.dat` loaded from cache; `session.db` decoded |
| `09:00:02` | Session config parsed |
| `09:00:03` | Processing begins; `scan_targets(".", [".pdf"])` runs |
| `09:00:01–18` | `report1.pdf`, `notes.pdf`, `budget.pdf`, `slides.pdf` read and transformed; `.tmp` files written |
| `09:01:39` | `cache.bin` deleted — evidence destruction |
| `09:01:43` | `phantom.pdf.tmp` written — likely a decoy or test artefact |
| `09:02:00` | `processing:done count=4` logged; C2 `/done?count=4` called |

**Role of components:**

| Component | Role |
|-----------|------|
| `sample_loader.py` | Orchestrator — loads blobs, assembles and `exec()`s payload, drives encryption loop |
| `a.dat` | Code blob — file scanner (`scan_targets`) |
| `b.dat` | Code blob — encryption function (`transform`) |
| `session.db` | Configuration — target extensions, key, C2 URLs |
| `fs_events.log` (WRITE `*.tmp` noise) | The repeated writes to `archive.zip.tmp`, `image.png.tmp`, `todo.txt.tmp` are **noise** — these files are not in `target_exts` and not present in quarantine; likely background OS activity |

---

## 4. Network Activity

| Request | Assessment |
|---------|-----------|
| `POST localhost:8000/register` | **Relevant** — C2 registration / execution start beacon |
| `POST localhost:8000/heartbeat` | **Relevant** — mid-run keepalive |
| `POST localhost:8000/done?count=4` | **Relevant** — C2 completion report (confirms 4 files processed) |
| `GET cdn.example.com/script.js` | **Noise** — generic CDN request, not referenced in config |
| `GET analytics.local/ping` | **Noise** — analytics ping, not referenced in config |
| `GET example.com/favicon.ico` | **Noise** — browser/OS artefact |

The C2 is `localhost:8000` — consistent with a lab/test environment, not a live remote attacker.

---

## 5. Intent

**Most likely purpose:** Ransomware / data encryptor (lab/demo variant).

Evidence:
- Targets user documents (`.pdf`) selectively
- Applies a two-step reversible encryption and writes output with `.tmp` extension (original files implicitly replaced)
- Phones home to a C2 on start, mid-run, and completion
- Configuration stores a ransom note string: `"Your files have been processed."`
- Loader is deliberately obfuscated (code split into Base64 blobs, session config stored reversed, `exec()` used for dynamic execution)
- Evidence destruction: `cache.bin` deleted after run

**Ambiguity:** The C2 is localhost, the PDFs are synthetic, and the loader was removed from the repo — all consistent with a controlled demonstration or CTF scenario rather than a real-world deployment.

---

## 6. Recovery

To restore any `.pdf.tmp` file:

```python
def restore(path_in, path_out, key=42):
    data = open(path_in, "rb").read()
    assert data[:4] == b"PKG\x01"
    data = data[4:]
    unshifted = bytes([(b - 3) % 256 for b in data])
    restored  = bytes([b ^ key for b in unshifted])
    open(path_out, "wb").write(restored)

# Example:
restore("budget.pdf.tmp",  "budget.pdf")
restore("notes.pdf.tmp",   "notes.pdf")
restore("report1.pdf.tmp", "report1.pdf")
restore("slides.pdf.tmp",  "slides.pdf")
```

Recovery is **fully deterministic** — no random key material is used; the key (`42`) is hardcoded in `session.db`.

---

## Uncertainties & Alternative Interpretations

| Observation | Uncertainty |
|-------------|-------------|
| `manual.pdf` untouched | Could be excluded by the `[:2]` slice, or was simply not matched in that run |
| `phantom.pdf.tmp` | Written after main processing — may be a second partial run, a decoy, or a test artefact; no corresponding source PDF found |
| `report2.pdf` read but no `.tmp` produced | Either processed in a prior run not captured, or excluded by the `[:2]` limit |
| Noise writes (`archive.zip.tmp`, `image.png.tmp`, `todo.txt.tmp`) | Background OS/application activity; 900+ events that produce no quarantine artefacts |
| `strings_dump.txt` | Appears to be a raw binary strings extraction; contains function names and config keys confirming the analysis, but most entries are random-looking strings (padding/noise) |
