# `license-guard` — Client License Key Verification & Protection

Installable Python client package (`license-guard`) with **zero external runtime dependencies**.
Your separate backend project handles the database CRUD and verification endpoint; every client project installs this package in its `requirements.txt`.

## 1. Install in Any Project (`requirements.txt`)

Add to your target project's `requirements.txt`:

```txt
# Local path
-e C:/Users/IT LONG TIME/Videos/lisence

# Or from Git
# git+https://github.com/your-org/license-guard.git
```

Then install:
```bash
pip install -r requirements.txt
```

If `license-guard` is removed from `requirements.txt` or uninstalled, importing `license_guard` in the project will immediately raise `ModuleNotFoundError` and fail to run.

## 2. Configure `.env` in the Target Project

```env
LICENSE_KEY=YOUR-LICENSE-KEY-HERE
LICENSE_API_URL=https://your-backend-domain.com
```
*(Also supports `LICENSE_ROUTE` or `LICENSE_SERVER_URL` instead of `LICENSE_API_URL`.)*

If `LICENSE_KEY` is missing or left blank (`LICENSE_KEY=`), `license_guard` prints an error and closes the program (`exit code 1`).

## 3. Protect Your Project

### In Python (`main.py` / entrypoint)
```python
from license_guard import require_license, protect

# Option A: Call directly at startup
require_license()

# Option B: Decorator on your main runner
@protect()
def main():
    print("App is running!")

if __name__ == "__main__":
    main()
```

### In `run.bat` / `run.sh`
```bat
@echo off
python -m license_guard check || exit /b 1
python main.py
```
```bash
#!/usr/bin/env bash
python3 -m license_guard check || exit 1
python3 main.py
```

By default (`verify_once=True`), the first run activates against your backend and writes `.license_lock.json` (bound to `LICENSE_KEY`, `project_name`, and `machine_id`). Subsequent runs verify locally without hitting the backend again. Pass `verify_once=False` (or `--always-verify`) to verify against the backend on every run.

To revoke/deactivate from the CLI:
```bash
license-guard deactivate
```

## 4. Separate Backend API Contract

Your separate backend project should expose:

### `POST /api/verify`
**Request JSON:**
```json
{
  "license_key": "LIC-XXXX",
  "project_name": "my-app",
  "current_user": "alice@HOSTNAME",
  "machine_id": "24-char-hash"
}
```
**Success Response (`200 OK`):**
```json
{
  "valid": true,
  "activation_id": "unique-activation-id"
}
```
**Failure Response (`401` / `403` / `404`):**
```json
{
  "valid": false,
  "error": "License invalid or usage limit reached"
}
```

### `POST /api/revoke` *(optional, for `deactivate_license()`)*
**Request JSON:**
```json
{
  "license_key": "LIC-XXXX",
  "activation_id": "unique-activation-id",
  "project_name": "my-app",
  "machine_id": "24-char-hash"
}
```
**Response (`200 OK`):**
```json
{
  "ok": true
}
```
