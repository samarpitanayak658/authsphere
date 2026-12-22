# AuthSphere

**AuthSphere | Secure Authentication & User Management System** is a small Flask application with a pastel HTML/CSS/JavaScript interface and PostgreSQL user storage.

## Requirements

- Python 3.10 or newer (CI uses Python 3.12)
- PostgreSQL 14 or newer and pgAdmin 4
- Git for version control; a GitHub account for remote hosting and Actions

## Run locally

1. Install PostgreSQL and pgAdmin 4. In pgAdmin, connect to your local server (right-click **Databases → Create → Database**, name it `authsphere_db`). Optionally create a login role under **Login/Group Roles → Create → Login/Group Role** (for example `authsphere_user`) and grant it privileges on `authsphere_db`. Use a strong local password.
2. In pgAdmin, select `authsphere_db`, open **Tools → Query Tool**, open `database/schema.sql`, and execute it. This creates the `users` table and the unique email constraint.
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

Tests are integration tests and deliberately use a separate disposable database. Never point them at your development or production database: the fixture drops and recreates the `users` table.

```sh
# Set DATABASE_URL to a dedicated authsphere_test_db first.
pytest -q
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

## Project layout

```text
app.py                       Flask routes and session authentication
database/schema.sql          PostgreSQL users table
templates/                   Login, registration, and dashboard pages
static/                      Styles and browser-side validation
tests/test_auth.py           PostgreSQL-backed authentication tests
.github/workflows/           CI and provider-neutral CD hook
```
