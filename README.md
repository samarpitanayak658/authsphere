# AuthSphere

**AuthSphere | Secure Authentication & User Management System** is a small Flask application with a pastel HTML/CSS/JavaScript interface and PostgreSQL user storage.

## Requirements

- Python 3.10 or newer (CI uses Python 3.12)
- PostgreSQL 14 or newer and pgAdmin 4
- Git for version control; a GitHub account for remote hosting and Actions

## Run locally

1. Install PostgreSQL and pgAdmin 4. In pgAdmin, connect to your local server (right-click **Databases → Create → Database**, name it `authsphere_db`). Optionally create a login role under **Login/Group Roles → Create → Login/Group Role** (for example `authsphere_user`) and grant it privileges on `authsphere_db`. Use a strong local password.
2. In pgAdmin, select `authsphere_db`, open **Tools → Query Tool**, open `database/schema.sql`, and execute it. This creates the `auth_accounts` table and the unique email constraint.
3. Open a terminal in this folder and create/activate an isolated Python environment:

   **Windows PowerShell**
   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS/Linux**
   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   ```

4. Install dependencies and prepare secrets:

   ```sh
   python -m pip install -r requirements.txt
   ```

   Copy `.env.example` to `.env`, then set `SECRET_KEY` to a long random value and `DATABASE_URL` to your PostgreSQL connection string. Example format:
   `postgresql://authsphere_user:your-password@localhost:5432/authsphere_db`
   Keep `.env` private; it is excluded by `.gitignore`. URL-encode special characters in the database password. You can generate a key with `python -c "import secrets; print(secrets.token_hex(32))"`.

5. Start the app with `python app.py`, then visit <http://127.0.0.1:5000>. Set `COOKIE_SECURE=true` when served over HTTPS. Keep `FLASK_DEBUG=false` outside local development.

## Security notes

- Passwords are stored as Werkzeug password hashes, never as plain text.
- Database values use parameterized queries, email uniqueness is enforced by PostgreSQL, and database errors are logged server-side without returning credentials or SQL details to users.
- Forms use session-bound CSRF tokens, login sessions use HTTP-only/Lax cookies, and `/dashboard` requires an authenticated session. Logout is a CSRF-protected POST.
- For production, set a private random `SECRET_KEY`, HTTPS, `COOKIE_SECURE=true`, and least-privilege database credentials. Add rate limiting and a real password-reset delivery flow before opening registration to the public.
- “Forgot password?” currently explains that reset is not enabled. No password reset email is sent.

## Tests and CI

Tests are integration tests and deliberately use a separate disposable database. Never point them at your development or production database: the fixture resets `auth_accounts` and requires both a separate `test` name segment (for example, `authsphere_test_db`) and an explicit `AUTHSPHERE_TEST_DB_RESET=1` opt-in. Environment variables take precedence over `.env`, so a test command can safely select its own disposable `DATABASE_URL`.

```powershell
# Set DATABASE_URL to a dedicated authsphere_test_db first, then explicitly allow the test fixture to reset it.
$env:DATABASE_URL = "postgresql://authsphere_user:your-password@localhost:5432/authsphere_test_db"
$env:AUTHSPHERE_TEST_DB_RESET = "1"
python -m pytest -q
```

The GitHub Actions CI workflow starts PostgreSQL 16 as a service, installs `requirements.txt`, and runs registration, duplicate email, login, logout, CSRF, and dashboard access tests on pushes and pull requests to `main`.

## Git and GitHub

Install Git for Windows (or Git for your platform), then open a new terminal so `git` is on `PATH`. From this project folder:

```sh
git init -b main
git status
git add .
git commit -m "Build AuthSphere authentication app"
```

Create a GitHub repository named **authsphere** at github.com. Do not initialize it with a README or license because this folder already has project files. Connect and upload:

```sh
git remote add origin https://github.com/YOUR-USERNAME/authsphere.git
git push -u origin main
```

Useful daily commands:

- `git status` shows changed, staged, and untracked files.
- `git add app.py` stages one file; `git add .` stages all current changes.
- `git commit -m "Explain the change"` records staged work with a meaningful message.
- `git push` uploads local commits; `git pull` fetches and integrates remote commits.
- `git diff` reviews unstaged edits; `git diff --staged` reviews what the next commit contains.

After pushing, open the repository’s **Actions** tab to inspect CI runs. Protect `main` in repository settings and require the CI job named `test` before merging pull requests. Each commit is a tracked snapshot; use `git log --oneline` to review history and `git show <commit>` to inspect a commit.

## Deployment workflow (not yet activated)

`.github/workflows/cd.yml` is a deployment hook that runs after a successful CI workflow. It intentionally contains no provider command and stays inactive unless the repository variable `DEPLOY_ENABLED` is set to `true`. No hosting provider has been selected and no deployment has occurred.

To activate it after choosing a provider:

1. Add the provider’s deployment credentials under **Settings → Secrets and variables → Actions → Secrets**. Use the exact secret names required by that provider’s deployment command; never put credentials in the workflow file.
2. Add any non-secret configuration as Actions variables, review the `production` environment protection settings, and replace the placeholder step in `cd.yml` with the provider’s documented deployment action or command.
3. Configure the CI job `test` as a required branch protection check. Make sure deployments use the tested commit/artifact and validate the workflow in a safe environment first.
4. Set `DEPLOY_ENABLED=true` under Actions variables only after the provider, command, secrets, and protections are ready. A successful CI run will then trigger the CD workflow.

## Local Power BI Desktop launcher

The dashboard button asks AuthSphere to issue a random launch code for the signed-in user. The Windows companion redeems the code once over HTTPS, then starts Power BI Desktop with the one PBIX path configured on that laptop. AuthSphere stores only the code hash in PostgreSQL. The code expires after two minutes and is deleted atomically on redemption. Render never receives the PBIX and does not connect to your laptop.

This opens the report in Power BI Desktop on the laptop where the companion is installed. It does not display or embed the report in the browser. Install Power BI Desktop locally and use HTTPS for the deployed AuthSphere URL.

### 1. Apply the additive PostgreSQL migration

Existing accounts are not changed. Apply `database/powerbi_launch_codes.sql` once to the PostgreSQL database used by the Render deployment. For example, from a secure terminal with `psql` installed and `DATABASE_URL` set to the Render database connection string:

```powershell
psql $env:DATABASE_URL -v ON_ERROR_STOP=1 -f database/powerbi_launch_codes.sql
```

Keep the connection string private. Do not put it in GitHub or paste it into source files. Fresh local databases can use the full `database/schema.sql`.

### 2. Configure the Windows companion

1. Keep the `windows-companion` folder in a stable local location. Do not put the PBIX in this repository; it should remain wherever you already keep it on your laptop.
2. Install Python 3 for Windows and ensure `pythonw.exe` is available on PATH. Power BI Desktop must also be installed.
3. Create `%LOCALAPPDATA%\AuthSphere` if it does not already exist. Copy `windows-companion\config.example.json` to `%LOCALAPPDATA%\AuthSphere\config.json`.
4. Edit `config.json`. Set `authsphere_url` to the HTTPS base URL of your Render app, without a trailing route. Set `pbix_path` to the full path of your existing `.pbix` file. Example:

   ```json
   {
     "authsphere_url": "https://your-authsphere-app.onrender.com",
     "pbix_path": "C:\\Users\\YourName\\Documents\\Superstore Sales Dashboard.pbix"
   }
   ```

   Keep this file on your laptop. The recommended `%LOCALAPPDATA%` location is outside the repository.

### 3. Register the `authsphere://` link

Open PowerShell, change directory to the local `windows-companion` folder, and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\register_protocol.ps1
```

This registers the protocol for the current Windows user only. Windows or your browser may ask which application should handle the link the first time. Keep the companion folder at the same location after registering it. To remove the registration, run:

```powershell
Remove-Item -LiteralPath 'HKCU:\Software\Classes\authsphere' -Recurse
```

### 4. Try the full workflow

1. Sign in to AuthSphere in a browser on the configured Windows laptop.
2. Open the protected dashboard and click **Load Power BI Dashboard**.
3. Allow the browser to open the AuthSphere link if prompted. The companion redeems the short-lived code with Render and opens the configured PBIX in Power BI Desktop.
4. Sign out from AuthSphere. The dashboard is protected again and the launch button requires a new authenticated request.

If the companion is not registered, register the link and retry. If the PBIX path is wrong, Power BI Desktop is unavailable, or Render cannot be reached, the companion shows an error. A code is one-use, so return to the dashboard to issue another after an error.

### Security and deployment notes

- The launch route requires the existing Flask session and CSRF token. The redemption endpoint accepts only a 43-character random code, stores no plaintext code, and consumes it once with a database delete.
- The companion accepts only `authsphere://launch?code=...`; the URL cannot specify a file, executable, or command. It uses an HTTPS AuthSphere base URL, `shell=False`, and the single PBIX path from its local configuration.
- Anyone who can use the signed-in browser on the configured laptop can request the same local report. This does not grant browser access to the PBIX or make another device open the laptop's Power BI Desktop.
- Deploy the updated Flask code after applying the additive migration. Without the table, the app reports that launch is temporarily unavailable while normal login, registration, dashboard, and logout remain available.
- The companion and app must both be tested on the actual Windows laptop and Render deployment before considering the workflow verified. Automated tests cover server authorization/code behavior and launcher input/config handling; they do not replace that end-to-end check.

## Project layout

```text
app.py                       Flask routes and session authentication
database/schema.sql          PostgreSQL auth_accounts table and launch-code table
templates/                   Login, registration, and dashboard pages
static/                      Styles and browser-side validation
tests/test_auth.py           PostgreSQL-backed authentication tests
.github/workflows/           CI and provider-neutral CD hook
```
