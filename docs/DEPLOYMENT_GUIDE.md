# Deployment Guide — Streamlit Community Cloud (Free Tier)

PakBrand AI is architected to deploy cleanly on **Streamlit Community Cloud** without Node.js, npm, Docker, or a paid VPS.

---

## 1. Repository Preparation
1. Create a GitHub repository (public or private) and initialize git in `C:\Users\HP\Desktop\PakBrandAI`.
2. Confirm `.gitignore` excludes sensitive files **before** committing:
   - `keys/ed25519_private.pem` (NEVER commit private keys!)
   - `.streamlit/secrets.toml`
   - `data/*.db`
   - `.venv/`
3. Include these required files in the repo:
   - `app.py`, `config/`, `services/`, `ui/`
   - `assets/config.json`, `assets/models/*` (~23.6 MB total — well within GitHub's 100 MB per-file limit), `assets/reports/*`
   - `requirements.txt` (uses `opencv-python-headless` for Debian cloud compatibility)
   - `packages.txt` (`libglib2.0-0`, `libgl1`)
   - `.streamlit/config.toml`
   - Note: `PakBrand_AI_Final.zip` and `QUICK_*.zip` are not needed once `assets/` is committed.

> **Important (PyTorch CPU on Linux Cloud):** In Streamlit Cloud, `pip install torch torchvision` automatically pulls Linux CPU/default wheels, which can be large. If build memory is tight, you can add `--extra-index-url https://download.pytorch.org/whl/cpu` as the first line in `requirements.txt` for cloud-only smaller CPU wheels.

---

## 2. Create the App on Streamlit Community Cloud
1. Sign in at https://share.streamlit.io with your GitHub account.
2. Click **Create app** → choose your repository and branch (`main`).
3. Set **Main file path** to `app.py`.
4. Open **Advanced settings**:
   - Select **Python 3.12**.
   - Paste your secrets (see `.streamlit/secrets.toml.example`):

```toml
ADMIN_BOOTSTRAP_USER = "admin"
ADMIN_BOOTSTRAP_PASSWORD = "ChooseAStrongPassword123!"

ED25519_PRIVATE_KEY_PEM = """-----BEGIN PRIVATE KEY-----
...copy from your local keys/ed25519_private.pem...
-----END PRIVATE KEY-----"""

ED25519_PUBLIC_KEY_PEM = """-----BEGIN PUBLIC KEY-----
...copy from your local keys/ed25519_public.pem...
-----END PUBLIC KEY-----"""
```

5. Click **Deploy**.

---

## 3. Cloud Persistence Note
Streamlit Community Cloud uses an **ephemeral filesystem**:
- **Signing Keys:** Passing `ED25519_PRIVATE_KEY_PEM` and `ED25519_PUBLIC_KEY_PEM` via **Secrets** guarantees QR codes issued locally and on the cloud validate identically across restarts.
- **SQLite Database:** Local `data/pakbrand.db` resets on container rebuilds/sleeps. For permanent multi-session cloud records after your defense, migrate `DatabaseService` to free-tier managed **PostgreSQL** (e.g., Supabase or Neon).
- **Local Demo Recommendation:** For your graduate-level defence tomorrow, run **locally via `run.bat`** (zero cold start, full offline reliability, persistent SQLite DB, instant CPU inference). Keep the cloud link as a secondary live demo!
