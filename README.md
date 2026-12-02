# Northstar — Digital Business Plan Generator

A local-first business planning workspace built with React, Vite, Flask, and SQLite. Business plans use a built-in template generator, so no AI API key is required.

## Run locally

1. Install frontend dependencies: `npm install`
2. Create and activate a Python virtual environment, then install `requirements.txt`.
3. Start the API: `python backend/app.py`
4. In another terminal, start the frontend: `npm run dev`
5. Open the URL printed by Vite (usually `http://localhost:5173`).

The SQLite database is created at `backend/instance/northstar.sqlite3`. Set `SECRET_KEY` for deployments and use HTTPS. For production, serve the built Vite assets and Flask API behind the same origin, turn off debug mode, and configure a strong secret key.

## Included

- Registration, login, cookie-backed sessions, and private user-owned plans
- Template generated business overview, market strategy, SWOT, 90-day roadmap, and financial estimates
- Editable plans, delete confirmation, search, dashboard and portfolio insights
- Revenue and expense chart plus downloadable PDF plan
- Health endpoint at `/api/health`
