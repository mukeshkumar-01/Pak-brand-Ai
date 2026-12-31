# SQLite Persistence, Recovery & Streamlit Secrets Guide

Production URL: `https://pakbrandai.streamlit.app`

> **Important Cloud Persistence Notice:**  
> Streamlit Community Cloud runs inside an **ephemeral container**. Any local SQLite file (`data/pakbrand.db`) and uploaded product images (`data/product_images/`) can be reset when the app restarts, sleeps, or redeploys.
>
> - **Demo catalogue (30 products):** Automatically restored when the SQLite database is empty using `assets/demo_seed.json`, `assets/products/demo/`, and `scripts/init_demo_db.py`.
> - **Newly registered products:** **Must be backed up regularly** using **Settings → Demo Data → Download Backup ZIP**, and restored with **Restore from Backup ZIP** after a cloud reset if needed.

---

## 1. Configure Ed25519 Signing Key in Streamlit Secrets

To ensure previously issued QR (`PB2.*`) and NFC (`N1.*`) tokens remain cryptographically verifiable across every restart, store your Ed25519 private key in **Streamlit Community Cloud Secrets** (never commit it to GitHub).

1. On your local machine (PowerShell), print your existing local private key so you can paste it into Streamlit Secrets:
   ```powershell
   Get-Content -Raw .\keys\ed25519_private.pem
   ```
   *(Never save this output inside the Git repository.)*

2. Open your deployed app dashboard on **Streamlit Community Cloud** → **Settings → Secrets**, and paste:
   ```toml
   APP_BASE_URL = "https://pakbrandai.streamlit.app"

   ED25519_PRIVATE_KEY_PEM = """
   -----BEGIN PRIVATE KEY-----
   <paste your Ed25519 private key lines here>
   -----END PRIVATE KEY-----
   """
   ```
   *(Optional: `ED25519_PUBLIC_KEY_PEM` is derived automatically if omitted. `ED25519_PRIVATE_KEY` is also accepted as an alias, and single-line `\n`-escaped PEM strings are normalized automatically.)*

3. Save Secrets and restart the app.
4. Confirm in **Settings → Demo Data → Backup & Recovery** that **Signing key source** shows **`secrets_or_env`**.

---

## 2. How Automatic Demo Initialization Works

- On server startup, `app.py` calls `auto_bootstrap_demo_if_empty()` (cached once per boot).
- If `products` is **empty** (`COUNT(*) == 0`), it runs `scripts/init_demo_db.py` to seed all 30 demo products with:
  - Stable IDs (`PKB-DEMO-0001` – `PKB-DEMO-0030`)
  - Stable serial numbers (`PKB-DEMO-SN-000001` – `PKB-DEMO-SN-000030`)
  - Stable simulated NFC references (`SIM-NFC-PK-000001` – `SIM-NFC-PK-000030`, `physical_uid = NULL`)
  - Production URLs (`https://pakbrandai.streamlit.app/?verify=...` and `?nfc=...`)
  - Synthetic demo verification scenarios (`verified_by = 'demo_scenario'`)
- If the database is **non-empty**, existing registrations are **never overwritten or deleted**.

Manual CLI execution:
```bash
python scripts/init_demo_db.py --base-url https://pakbrandai.streamlit.app --only-if-empty
```

---

## 3. Backup & Restore Workflow (Admin Only)

Located in **Settings → Demo Data → Backup & Recovery (SQLite Persistence)**:

1. **Download Backup ZIP (`PakBrand_SQLite_Backup.zip`)**
   - Consistent online SQLite snapshot (`sqlite3.Connection.backup()`)
   - Uploaded/registered product images
   - `manifest.json` (version, row counts, base URL, public key fingerprint)
   - **Never includes private keys, `.pem`, `.key`, or `secrets.toml`.**
2. **Restore from Backup ZIP**
   - Validates ZIP integrity, rejects path traversal / key files, and validates SQLite tables before touching the live DB.
   - **Merge mode (default):** Inserts only missing records and images — preserves existing registrations.
   - **Replace mode:** Creates a timestamped pre-restore safety backup before replacing the SQLite file.
