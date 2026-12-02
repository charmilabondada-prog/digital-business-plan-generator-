# Northstar — Digital Business Plan Generator

A local-first business planning workspace built with React, Vite, Flask, and SQLite. Business plans use a built-in template generator, so no AI API key is required.

## Run locally

From the project root in PowerShell:

```powershell
npm.cmd install
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Replace the sample `SECRET_KEY` in `backend\.env` with a long random local value. Then run the API and frontend in separate terminals. Check the API with `Invoke-RestMethod http://127.0.0.1:5000/api/health`; it should return `status: ok`.

```powershell
python backend\app.py
```

```powershell
npm.cmd run dev
```

Open `http://localhost:5173`. With `VITE_API_BASE_URL` unset, Vite proxies `/api` to the local Flask server at `http://127.0.0.1:5000`.

Run the existing backend tests from the project root with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v
```

To verify the frontend production build locally, run `npm.cmd run build` from the project root.

## Production deployment

- Render: create the web service from `render.yaml`. The blueprint generates `SECRET_KEY`; set `FRONTEND_URL` to the full deployed Vercel origin (for example, `https://your-project.vercel.app`). The service binds to Render's `PORT`, and secure cross-site cookies are enabled.
- Vercel: import the repository and use the included `vercel.json`. Add `VITE_API_BASE_URL` in the Vercel project environment settings, set to the Render service origin (no `/api` suffix), then rebuild.
- Keep secrets in Render environment settings. Do not put `SECRET_KEY` or any API key in a `VITE_*` variable or frontend source.
- The Render blueprint mounts persistent storage at `backend/instance` so user accounts and saved plans survive service replacement or restart.

The SQLite database is created at `backend/instance/northstar.sqlite3`. Production uses a strong server-side secret and HTTPS with secure cross-site session cookies.

## Included

- Registration, login, cookie-backed sessions, and private user-owned plans
- Template generated business overview, market strategy, SWOT, 90-day roadmap, and financial estimates
- Editable plans, delete confirmation, search, dashboard and portfolio insights
- Revenue and expense chart plus downloadable PDF plan
- Health endpoint at `/api/health`
