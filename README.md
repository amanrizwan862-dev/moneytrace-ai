# MoneyTrace AI

MoneyTrace AI is an academic research prototype for explainable anti-money-laundering analysis. The application combines tabular anomaly detection, directed transaction graphs, financial behavior rules and an evidence-based six-agent workflow for human investigation. See [the specification](docs/project-specification.md) and [development progress](DEVELOPMENT_PROGRESS.md).

The current workspace includes local authentication, the overview dashboard, responsive navigation and dedicated page layouts. The Dataset Upload Center imports CSV and Excel, and the dashboard shows the selected dataset and its real transaction count. Hybrid analysis produces transaction and account risk scores, structured evidence and supported research metrics. Six tracked backend agents produce findings and investigation summaries. The Investigation Center saves cases, answers questions using case evidence, and supports optional Gemini guidance.

## Open in VS Code

Open `D:\Money Laundering Detector` as a folder. Run the backend and frontend commands below in separate VS Code integrated PowerShell terminals. Each command block starts from the project folder.

## Backend

Use Python 3.14. On the first run, create the project-local environment and initialize the SQLite database.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --cache-dir .tools/pip-cache -r backend/requirements-lock.txt
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m app.seed
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

The database is stored in `data/moneytrace.sqlite3`. Use `backend/.env.example` as a reference for local settings. Open [API documentation](http://127.0.0.1:8000/docs) when the backend is running.

## Frontend

Use Node.js 24. When using the portable copy stored in this workspace, put it on PATH for this terminal before running npm.

```powershell
$node = Get-ChildItem -LiteralPath '.tools' -Directory -Filter 'node-v24.*-win-x64' |
  Select-Object -First 1
if ($node) { $env:Path = "$($node.FullName);$env:Path" }
$nodeCache = Join-Path (Get-Location) '.tools/npm-cache'
Set-Location frontend
npm.cmd ci --cache $nodeCache
npm.cmd run dev
```

Open [MoneyTrace AI](http://127.0.0.1:5173). The development server forwards API requests to FastAPI.

## Demo login

- Email `demo@moneytrace-demo.org`
- Password `MoneyTrace-Demo-2026`

These are credentials for the seeded local demo account. To create a separate administrator, run `..\.venv\Scripts\python.exe -m app.seed --admin-email your-address@your-domain.com` from `backend` and enter the password at the prompt.

## Upload and review a dataset

1. Open **Datasets** and choose a UTF-8 CSV or an Excel workbook in XLSX or XLS format.
2. Review the first page of rows and map the timestamp, sender account, receiver account and amount. Optional fields cover IDs, currency, transaction type, balances and research labels.
3. Choose the appropriate date format and select **Review data quality**. Review the affected source rows and choose whether to exclude them before importing.
4. Select the imported dataset in the library. The overview shows its real transaction count. Use the library to revisit the quality report or remove the dataset.

Files use a comma-delimited CSV header or the first Excel sheet. The limits are 8 MiB, 50,000 data rows, 80 columns and 1,000,000 data cells. Use plain positive decimal amounts with at most six decimal places and no thousands separators. Dates support ISO, DD/MM/YYYY and MM/DD/YYYY. Timestamps without an offset are treated as UTC. Store account IDs with leading zeros as text in Excel. Original IDs and currency codes are preserved, and imported amounts remain attached to their source currency. Reviewing and importing are separate steps. Draft rows are replaced by normalized records after import, so remapping an imported file requires uploading it again.

After updating backend code, apply the migration and restart the backend from the Backend section. The interactive API reference describes the dataset endpoints.

## Run hybrid detection

1. Upload and select a dataset, then open **Overview** and click **Run analysis**.
2. Review **Transactions** for scores and supporting evidence, **Suspicious Accounts** for account rankings, and **Risk Analytics** for performance metrics where labeled holdout data is available.
3. For a fuller local demonstration, browse to `demo/synthetic-detection-sample.csv` and use the suggested mapping. The sample is explicitly synthetic and contains enough transactions to exercise Isolation Forest, patterns and the labeled evaluation.

One-row files still receive graph and rule outcomes. Isolation Forest requires at least 12 imported rows. Prototype scores prioritize human review. See [detection and research evaluation](docs/research-evaluation.md) for configuration, limitations and measured synthetic results.

## Investigations

Run analysis, then open **Investigation Center** to see agent progress and investigate a transaction or account. See [the agent workflow](docs/agent-workflow.md) for case review, evidence boundaries and optional Gemini setup.

## Network, analytics and exports

See the [workspace guide](docs/workspace-guide.md) for account and transaction exploration, the interactive money-flow network, report types and saved settings.

## One-click demo

After signing in, click **Load synthetic demo** on **Overview** or **Datasets**. The app imports the 138 synthetic transfers, selects that dataset and runs the six agents. Reopening the demo reuses the same dataset and any completed analysis. The synthetic dataset and its exported reports carry a **Synthetic demo** label.

To demonstrate a case, open **Investigation Center**, select a scored account or transaction, and click **Start investigation**. Generate an **AI Investigation Summary** PDF in **Reports**, or use **Money Flow Network** to explore transfers.

## Verification and documentation

```powershell
.\.venv\Scripts\python.exe scripts\verify.py
```

This command checks the backend, clean migrations, production build, components and Microsoft Edge workflow in an isolated database. It leaves the application database untouched. See [verification results](docs/final-verification.md), [architecture](docs/architecture.md), and [research evaluation](docs/research-evaluation.md).


## Public university demo on Vercel

The public entry opens the workspace without signing in. It serves the bundled synthetic sample, saved analysis, a saved investigation case, and generated PDF/CSV reports through a read-only FastAPI backend. On the dashboard, **Load synthetic demo** reloads the bundled sample and **Run analysis again** recomputes its results through the six analysis agents. The rerun updates the dashboard summary for the current visit. The **Reports** form generates fresh PDFs and CSVs from the synthetic snapshot, with download links available while the Reports page is open. In **Investigation Center**, open transaction or account cases, ask evidence questions, mark cases reviewed, and export them from **Reports**. New demo cases and their statuses are saved in the current browser tab. Dataset uploads, editable settings, and server-side history are available in the local workspace.

The Vercel configuration lives at the GitHub repository root. Import the repository in Vercel with the root directory left at the repository root. The configuration builds the Vite frontend and routes API calls to the Python function. The public demo has its own SQLite snapshot and does not read the local project database or use Gemini credentials.

To refresh the public snapshot after changes to the analysis pipeline, run this from the project root after installing the local backend dependencies.

```powershell
.\.venv\Scripts\python.exe scripts\prepare_public_demo.py
```

The script creates a new database from the bundled synthetic CSV, runs the same six-agent analysis, saves a case and reports, and replaces only the generated demo snapshot. The full authenticated workspace remains available through the local startup instructions above.
