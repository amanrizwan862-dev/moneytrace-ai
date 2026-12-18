# Final acceptance and verification

## Run the checks

From the project root in VS Code, after installing the backend and frontend dependencies, run:

```powershell
.\.venv\Scripts\python.exe scripts\verify.py
```

The verifier uses Microsoft Edge, a fresh SQLite database, isolated loopback ports and a synthetic dataset. It includes the backend test suite, a fresh Alembic migration, TypeScript validation, the production Vite build, component tests and browser tests. Logs and downloaded test files go to `data/verification/`. By default the tests exercise the local investigation provider; the Gemini response tests use mocked requests.

| Acceptance area | Verified behavior |
| --- | --- |
| Startup and authentication | FastAPI and Vite communicate using the development proxy. Protected routes, sign-in, Remember me, session reload and sign-out work. |
| Dataset workflow | CSV, XLSX and XLS parsing, alternate column mapping, source preview, quality checks, exclusion confirmation, history, selection and deletion. Oversized, empty and malformed files are covered. |
| Detection and evaluation | Isolation Forest eligibility, chronological Random Forest evaluation, real network edges, behavioral signals, stored risk scores and structured evidence. Both synthetic and publisher-derived benchmark measurements are recorded. |
| Multi-agent execution | Six actual stages, status transitions, stored outputs, failed-stage retry, timed-out run recovery and atomic publication. |
| Investigation | Saved transaction and account cases, connected accounts, readable explanations, evidence-based Q&A and review status. Gemini request/response validation has mock coverage; live credentials are required to verify the optional external service. |
| Frontend and network | Real charts, data filters, node and edge selection, path highlighting, PNG export and keyboard-accessible controls. Desktop, tablet and phone layout smoke checks run in Edge. |
| Exports and preferences | Six real PDF and CSV report types, owner-scoped downloads, CSV spreadsheet-safe values, deletion cleanup and detection settings. |
| Demonstration | The **Load synthetic demo** action imports, selects and analyzes the included 138-transaction sample. The dataset is visibly labeled and remains synthetic in reports. |
| Project guide | README, tracked phases, architecture and execution diagrams, environment example, locked dependencies, API schema and research documentation. |

The browser suite covers a manual CSV upload with mapping and quality review, the six-agent run and its evidence, report generation and download, and a single-click demo through a saved account investigation PDF. It also imports a legacy Excel file and checks phone viewport navigation with reduced motion.

The prototype is intended for the local academic workflow. The IBM benchmark literature and experimental measurements provide research context. They do not establish real-world accuracy or regulatory readiness.

## Visual and research follow-up

See the [populated design review](design-review.md) and the [independent public threshold experiment](research-evaluation.md#subsequent-threshold-experiment).

## Remaining provider check

Backend verification now includes 22 tests, covering both local and simulated Gemini-backed investigation cases and checking that external requests require case consent. The live Gemini API check passed with Gemini 3.5 Flash-Lite and the synthetic evidence case. A private API key remains necessary to enable live requests in other environments. The [archived design references](design-references/README.md) and [populated captures](design-review.md) are stored separately.
