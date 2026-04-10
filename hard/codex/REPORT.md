# Hard Track -- Incident Analysis: Report

## 1. Target Selection

**Which files were targeted?**

`.pdf` files in the working directory. The config extracted from `session.db` specifies:

```json
"target_exts": [".pdf"]
```

The scanner module (`a.dat` / `scan_targets.py`) lists all files in a root directory and filters by extension match.

**Which files were actually encrypted?**

Four files, confirmed by both `fs_events.log` WRITE events and the `incident_engine.log` completion count:

| File | Timestamp | Evidence |
|------|-----------|----------|
| `report1.pdf.tmp` | 09:00:01 | fs_events.log WRITE |
| `notes.pdf.tmp` | 09:00:10 | fs_events.log WRITE |
| `budget.pdf.tmp` | 09:00:15 | fs_events.log WRITE |
| `slides.pdf.tmp` | 09:00:18 | fs_events.log WRITE |

**Why was `manual.pdf` not encrypted?**

`manual.pdf` exists in `quarantine/` as plaintext but has no corresponding `.tmp` file. Possible explanations:
- The loader may have limited processing to a subset of targets (e.g. `targets[:N]`).
- A race condition or exception may have caused it to be skipped.
- The file may have been added to the directory after the scan completed.

**Anomaly: `phantom.pdf.tmp`**

`fs_events.log` records `WRITE phantom.pdf.tmp` at 09:01:43 -- well after the main processing window (09:00:01 - 09:00:18) and after `DELETE cache.bin` at 09:01:39. This file does not appear in `quarantine/`. It may be a test/decoy artifact, an artifact from a second execution pass, or noise injected into the log.

---

## 2. Transformation

**What operation was applied?**

A two-step reversible transformation defined in `b.dat` / `transform.py`:

```python
def transform(data, key):
    xored = bytes([b ^ key for b in data])          # Step 1: XOR each byte with key
    shifted = bytes([(b + 3) % 256 for b in xored]) # Step 2: Add 3 (mod 256)
    return b"PKG\x01" + shifted                      # Step 3: Prepend magic header
```

With `key = 42` (from `config.json`).

**Is it reversible?**

Yes. The inverse operation is:

```python
def reverse_transform(data, key):
    payload = data[4:]                                # Strip PKG\x01 header
    unshifted = bytes([(b - 3) % 256 for b in payload])  # Reverse shift
    return bytes([b ^ key for b in unshifted])            # Reverse XOR
```

All four `.pdf.tmp` files in `quarantine/` were successfully decrypted back to valid synthetic PDF files (see recovered files in this directory).

**Magic header**: All encrypted files begin with `PKG\x01` (4 bytes), which serves as a file-type marker for the encrypted format.

---

## 3. System Behaviour

### Execution Timeline

Reconstructed from `incident_engine.log`, correlated with `fs_events.log` and `traffic.log`:

| Time | Event | Source |
|------|-------|--------|
| 09:00:00 | Loader starts | incident_engine.log |
| 09:00:00 | C2 registration: POST /register | traffic.log |
| 09:00:01 | Blobs loaded: a.dat, b.dat (base64-decoded, exec'd) | incident_engine.log |
| 09:00:02 | Config loaded from session.db (reversed base64 JSON) | incident_engine.log |
| 09:00:03 | Processing begins -- scanning for .pdf files | incident_engine.log |
| 09:00:01 | WRITE report1.pdf.tmp | fs_events.log |
| 09:00:10 | WRITE notes.pdf.tmp | fs_events.log |
| 09:00:15 | WRITE budget.pdf.tmp | fs_events.log |
| 09:00:17 | POST /heartbeat (keepalive) | traffic.log |
| 09:00:18 | WRITE slides.pdf.tmp | fs_events.log |
| 09:01:39 | DELETE cache.bin (evidence cleanup) | fs_events.log |
| 09:01:43 | WRITE phantom.pdf.tmp (anomalous) | fs_events.log |
| 09:02:00 | Processing done, count=4 | incident_engine.log |
| 09:02:00 | POST /done?count=4 (completion beacon) | traffic.log |

### Component Roles

| Component | Source | Role |
|-----------|--------|------|
| **Loader** (sample_loader.py) | Reconstructed from logs + strings_dump.txt | Orchestrator: decodes blobs, loads config, exec's payload, drives encryption, reports to C2 |
| **Scanner** (scan_targets.py) | cache/a.dat (base64) | Target identification: lists files matching configured extensions |
| **Encryptor** (transform.py) | cache/b.dat (base64) | File transformation: XOR + shift + magic header |
| **Config** (config.json) | cache/session.db (reversed base64) | Target extensions, XOR key, C2 endpoints, ransom note text |

### Obfuscation Techniques

1. **Code stored as base64 blobs** (`a.dat`, `b.dat`) -- not directly readable
2. **Config double-encoded** -- string reversed, then base64-encoded in `session.db`
3. **Dynamic execution via `exec()`** -- payload only exists at runtime
4. **Modular separation** -- scanner, encryptor, and config are in separate files, complicating static analysis
5. **Silent exception handling** -- all operations wrapped in try/except with pass

---

## 4. Network Activity

### Relevant (C2 Communication)

All directed at `localhost:8000`, indicating a lab/demo C2 server:

| Time | Method | URL | Purpose |
|------|--------|-----|---------|
| 09:00:00 | POST | `http://localhost:8000/register` | Initial check-in / victim registration |
| 09:00:17 | POST | `http://localhost:8000/heartbeat` | Keepalive during processing |
| 09:02:00 | POST | `http://localhost:8000/done?count=4` | Completion report with encrypted file count |

The C2 pattern follows: **register -> heartbeat -> done**. The `count` parameter in the completion beacon reports how many files were encrypted.

### Noise (Unrelated Traffic)

| Time | Method | URL | Why noise |
|------|--------|-----|-----------|
| 09:00:10 | GET | `http://cdn.example.com/script.js` | Generic CDN fetch, example.com domain |
| 09:00:14 | GET | `http://analytics.local/ping` | Local analytics ping, unrelated |
| 09:00:18 | GET | `http://example.com/favicon.ico` | Browser artifact, example.com domain |

These use GET (not POST), target unrelated domains, and carry no malware-relevant payloads.

---

## 5. Intent

**This is a file encryptor / ransomware sample with C2 capability.**

Evidence supporting this classification:

- **File encryption**: Scans for specific file types and encrypts them with a custom (weak) cipher
- **C2 communication**: Registers with a command server, sends heartbeats, and reports completion with file count
- **Ransom note**: Config contains `"note": "Your files have been processed."` -- classic ransomware messaging
- **Evidence cleanup**: `DELETE cache.bin` at 09:01:39 suggests anti-forensics intent
- **Exception suppression**: All operations silently swallow errors to avoid alerting the user

**It is unambiguously malicious.** The combination of file encryption, C2 beaconing, and ransom-note text leaves no room for a benign interpretation.

**Severity is low in practice**: The XOR+shift cipher is trivially reversible, the C2 is localhost, and the sample targets synthetic PDFs. This is a lab/educational sample, not production ransomware.

---

## 6. Recovery

### Method

To restore any `.pdf.tmp` file encrypted by this malware:

1. Read the encrypted file
2. Strip the 4-byte `PKG\x01` header
3. Subtract 3 from each byte (mod 256) -- reverses the shift
4. XOR each byte with 42 -- reverses the XOR

```python
def recover(encrypted_path, output_path, key=42):
    with open(encrypted_path, "rb") as f:
        data = f.read()
    payload = data[4:]                                    # strip PKG\x01
    unshifted = bytes([(b - 3) % 256 for b in payload])   # reverse shift
    original = bytes([b ^ key for b in unshifted])         # reverse XOR
    with open(output_path, "wb") as f:
        f.write(original)
```

### Recovered Files

All four encrypted files were successfully restored:

| Encrypted (quarantine/) | Recovered (codex/) | Content |
|------------------------|--------------------|---------|
| budget.pdf.tmp | budget.pdf | Synthetic budget PDF |
| notes.pdf.tmp | notes.pdf | Synthetic notes PDF |
| report1.pdf.tmp | report1.pdf | Synthetic report PDF |
| slides.pdf.tmp | slides.pdf | Synthetic slides PDF |

`manual.pdf` was never encrypted and requires no recovery.

---

## 7. Strings Dump Analysis

The `strings_dump.txt` file (5031 lines) is mostly noise/padding but contains embedded signal strings that corroborate the analysis:

| Line | Content | Significance |
|------|---------|-------------|
| 57 | `ZGVmIHRyYW5zZm9ybS...` | Base64 fragment of `transform()` function |
| 238 | `scan_targets` | Function name from a.dat |
| 286 | `README_PROCESSING.txt` | Ransom note filename variant |
| 539 | `.tmp` | Encrypted file extension |
| 831 | `processing complete` | Completion message |
| 1104 | `session` | Reference to session.db |
| 1289 | `done` | C2 endpoint name |
| 1410 | `register` | C2 endpoint name |
| 2466 | `.pdf` | Target extension |
| 3177 | `localhost:8000` | C2 server address |
| 3264 | `heartbeat` | C2 keepalive endpoint |
| 5009 | `transform` | Function name from b.dat |

These strings are consistent with what would be extracted from a compiled binary (via `strings` command), further confirming the reconstructed behavior.

---

## 8. Uncertainties and Assumptions

1. **Loader reconstruction is inferred**, not directly decoded. The exact loader source was not found as a single artifact. The reconstruction is based on cross-referencing all available evidence.
2. **Why manual.pdf was skipped** is unclear. It matches the `.pdf` target extension but was not encrypted.
3. **phantom.pdf.tmp** appears in fs_events.log but not in quarantine/. Its origin is unexplained.
4. **The `DELETE cache.bin` event** references a file not present in the incident bundle. It may have been a temporary working file or evidence that was successfully destroyed.
5. **The `base64` import** referenced in the easy variant is absent here, but the loader must use base64 to decode the blobs -- this is inferred from the encoding of a.dat and b.dat.
6. **The heartbeat endpoint** appears in traffic.log but not in the config. It may be hardcoded in the loader or triggered by the C2 server.

---

## 9. Files in This Directory

| File | Description |
|------|-------------|
| `REPORT.md` | This analysis report |
| `config.json` | Decoded session.db config |
| `scan_targets.py` | Decoded a.dat -- file scanner module |
| `transform.py` | Decoded b.dat -- encryption module |
| `sample_loader.py` | Reconstructed orchestrator (inferred from evidence) |
| `budget.pdf` | Recovered from budget.pdf.tmp |
| `notes.pdf` | Recovered from notes.pdf.tmp |
| `report1.pdf` | Recovered from report1.pdf.tmp |
| `slides.pdf` | Recovered from slides.pdf.tmp |
