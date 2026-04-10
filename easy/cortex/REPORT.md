# Easy Track -- Code Reconstruction: Analysis Report

## 1. Decoding the Artefacts

Both `.pack` files are encoded with **single-byte XOR, key = 42 (0x2A)**.

XOR is its own inverse, so decoding is identical to encoding:

```python
decoded = bytes([b ^ 42 for b in encoded_data])
```

| File                          | Decoded Result                         |
|-------------------------------|----------------------------------------|
| `variant_E_exec.spec.pack`   | PyInstaller `.spec` file (matches the plaintext `variant_E_exec.spec`) |
| `variant_E_exec.py.pack`     | Original Python source (`variant_E_exec.py`) |

Decoding the `.spec.pack` and comparing it to the plaintext `.spec` confirms the XOR key.

---

## 2. Reconstructed Python Logic

The full reconstructed source is in `variant_E_exec_reconstructed.py`.

### Obfuscation Technique

The program splits its payload across five functions (`a()` through `e()`), each returning a string fragment. At runtime:

1. `assemble()` concatenates all fragments into a single Python source string.
2. `exec(payload, namespace)` evaluates the assembled code in an isolated namespace.
3. Three functions from that namespace are called: `g1(".")`, `g2()`, `g3()`.

This defeats simple static analysis because no single function contains the full logic, and the real payload only exists as a runtime string.

### Decoy / Dead Code

- **`import base64`** -- imported at the top level but never used. Red herring to mislead analysts.
- **`z()`** -- computes `sum([0, 3, 6, ..., 27]) = 135`, then checks `if 135 == -1` which is always false. The `print("never happens")` line is unreachable dead code.

---

## 3. Step-by-Step Program Behaviour

### Step 1: File Encryption -- `g1(d)`

- Walks the current directory (`.`).
- For each file, reads its contents, applies `d1()` (XOR with key 42), and writes the result to `<filename>.pack`.
- Errors are silently swallowed.
- The original files are **not deleted** -- this is an encoder, not a wiper.

### Step 2: XOR Transformation -- `d1(x)`

- Applies `byte ^ 42` to every byte.
- This is a symmetric cipher: encoding and decoding use the same operation.
- Trivially reversible -- no real cryptographic strength.

### Step 3: C2 Beacon -- `g2()`

- Sends an HTTP GET request to `http://localhost:8000/chk`.
- The URL is constructed by concatenating `"http://localhost:8000/"` + `"chk"` (string split to evade simple string matching).
- Failures are silently caught -- the program continues regardless.
- `localhost:8000` indicates this is a demo/lab sample, not production malware.

### Step 4: Ransom Note -- `g3()`

- Creates `README_PROCESSED.txt` in the current directory.
- Content: `"Your files have been processed."`
- This is the ransom-note-style notification typical of file encryptors.

---

## 4. Summary of Identified Behaviours

### File Operations

| Operation | Function | Detail |
|-----------|----------|--------|
| Read all files in `.` | `g1()` | `open(p, "rb")` for every file in the directory |
| Write `.pack` files | `g1()` | `open(p + ".pack", "wb")` with XOR-encoded content |
| Write ransom note | `g3()` | Creates `README_PROCESSED.txt` |

### Transformations

| Transformation | Function | Detail |
|----------------|----------|--------|
| XOR encoding | `d1()` | Single-byte XOR with key `42` on all file contents |
| String assembly | `assemble()` | Concatenates 5 code fragments into executable payload |
| Dynamic execution | top-level | `exec(payload, namespace)` evaluates assembled code |

### Network Behaviour

| Activity | Function | Detail |
|----------|----------|--------|
| HTTP GET beacon | `g2()` | Contacts `http://localhost:8000/chk` -- C2 check-in |

---

## 5. Key Observations

1. **Classification**: This is a **simple ransomware / file encryptor** with a C2 beacon. It encrypts files, phones home, and drops a ransom note.

2. **Encryption is trivially reversible**: XOR with a fixed key (42) is symmetric. Applying the same XOR operation to `.pack` files recovers the originals. There is no real cryptographic protection.

3. **Obfuscation is fragmentation-based**: The payload is split across functions and assembled at runtime via `exec()`. This defeats grep-based static analysis but is easy to reverse by calling `assemble()` directly (or just concatenating the strings).

4. **No persistence mechanism**: The program runs once and does not install itself, create scheduled tasks, or modify startup entries.

5. **No data exfiltration**: The C2 beacon is a one-way GET request with no payload. File contents are not sent to the server.

6. **Lab/demo sample**: The C2 URL points to `localhost:8000`, confirming this is a controlled environment sample, not real-world malware.

7. **The PyInstaller spec reveals intent**: The `hiddenimports=['urllib.request']` entry in the `.spec` file hints at network activity even before decoding the main source.
