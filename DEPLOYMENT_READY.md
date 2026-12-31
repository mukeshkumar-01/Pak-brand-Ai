# PakBrand AI — Streamlit Community Cloud Deployment Guide

This package is pre-configured to unzip, push directly to GitHub, and deploy on **Streamlit Community Cloud** with zero extra setup.

---

## Step 1 — Unzip & Push to GitHub
1. Extract `PakBrandAI_Streamlit_Deploy.zip` into a new empty folder (for example `PakBrandAI-Deploy`).
2. Create a new GitHub repository (public or private).
3. Push all files:
   ```bash
   cd PakBrandAI-Deploy
   git init
   git add .
   git commit -m "Deploy PakBrand AI (TailAdmin V2.0)"
   git branch -M main
   git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
   git push -u origin main
   ```
   > **Size & Security Check:** Total `assets/` is **~25 MB** (largest file `mobilenet_features.pt` is **11.54 MB** — well below GitHub's 100 MB limit, so Git LFS is **not** needed). Private keys (`keys/*.pem`), local databases (`data/*.db`), and `.streamlit/secrets.toml` are intentionally excluded from this ZIP and ignored by `.gitignore`.

---

## Step 2 — Deploy on Streamlit Community Cloud
1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
2. Click **Create app → Yup, I have an app**.
3. Select:
   - **Repository:** `<YOUR_USERNAME>/<YOUR_REPO>`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. Click **Advanced settings** and set:
   - **Python version:** `3.12` *(matches `.python-version`)*
5. Click **Deploy!** (first install downloads PyTorch + Ultralytics and takes ~2–4 minutes).

---

## Step 3 — Optional Secrets (Recommended for Stable QR/NFC Links)
In Streamlit Cloud → **App settings → Secrets**, paste and customize:

```toml
# Public URL of your deployed Streamlit app (used inside generated QR & NFC URLs)
APP_BASE_URL = "https://your-app-name.streamlit.app"

# Optional: persist Ed25519 signing keys across cloud restarts
# (Paste contents of your local keys/ed25519_private.pem and keys/ed25519_public.pem)
# ED25519_PRIVATE_KEY_PEM = """-----BEGIN PRIVATE KEY-----
# ...
# -----END PRIVATE KEY-----"""
# ED25519_PUBLIC_KEY_PEM = """-----BEGIN PUBLIC KEY-----
# ...
# -----END PUBLIC KEY-----"""

# Optional: pre-seed an admin account (otherwise created via first-run UI)
# ADMIN_BOOTSTRAP_USER = "admin"
# ADMIN_BOOTSTRAP_PASSWORD = "ReplaceWithStrongPassword123!"
```

---

## Cloud Deployment Notes
- **Python packages:** Defined in `requirements.txt` (`opencv-python-headless` for Linux; optional Windows USB `pyscard` is commented out).
- **OS packages:** Defined in `packages.txt` (`libglib2.0-0`, `libgl1`, `fonts-dejavu-core`).
- **Ephemeral cloud filesystem:** Streamlit Community Cloud resets local SQLite (`data/pakbrand.db`) on app redeploy/sleep. Supply `ED25519_PRIVATE_KEY_PEM` / `ED25519_PUBLIC_KEY_PEM` in Secrets so previously printed QR/NFC signatures stay valid, or switch to a persistent database if long-term production storage is needed.
- **Physical NFC note:** Because `*.streamlit.app` uses **HTTPS**, your iPhone 14 Pro can open generated NDEF URLs from anywhere (not just same Wi-Fi!).
- **Local run:** `run.bat` (Windows) or `streamlit run app.py`.
