# Application architecture

```mermaid
flowchart LR
    U[Browser] --> R[React and TypeScript]
    R --> P[Vite same-origin API proxy]
    P --> F[FastAPI]
    F --> S[(SQLite)]
    F --> I[CSV and Excel normalization]
    F --> A[Analysis worker]
    A --> M[Scikit-learn and NetworkX]
    M --> S
    F --> E[PDF and CSV exports]
    E --> S
    F --> T[Evidence-based investigations]
    T -. optional per-case consent .-> G[Gemini structured guidance]
```

The FastAPI backend scopes datasets, analysis, cases and reports to the signed-in owner. SQLite stores sessions, dataset preferences, normalized transactions, versioned analysis configurations, evidence, agent status and reports. Alembic migrations build the schema on a fresh database or update an existing one. Uploaded draft cells are retained until import or deletion. After import, normalized records and data-quality findings remain. The frontend uses the same-origin proxy for API calls and keeps data filters in their individual pages.

Analysis is a bounded local background job. A dataset has one active run at a time. Completed results become visible as a single snapshot after the six stages finish. Cases store evidence associated with their original run. The browser draws the bounded network from saved results and normalized transfers. Generated PDF and CSV content is stored with its dataset, so deletion removes the associated downloads.

## Workspace layout

| Directory | Contents |
| --- | --- |
| `backend/app/api/routes` | Authentication, ingestion, analysis, workspace, agents, reports and settings endpoints |
| `backend/app/analysis` | Chronological features, graph and behavior detection, evaluation and background execution |
| `backend/app/agents` | Agent contracts and services, case evidence, local summaries and optional Gemini guidance |
| `backend/app/database` | SQLAlchemy models and connection configuration |
| `backend/migrations` | Numbered database revisions |
| `frontend/src` | Pages, shared components, typed clients and styles |
| `demo` | Synthetic CSV, generator and public research benchmark runner |
| `data` | Local SQLite, test artifacts, logs and cached research inputs |
| `scripts` | Repeatable project checks |
| `docs` | Specification, architecture, development guides and evaluated measurements |

The running backend provides [interactive OpenAPI documentation](http://127.0.0.1:8000/docs). [Agent workflow](agent-workflow.md) · [Workspace features](workspace-guide.md) · [Research evaluation](research-evaluation.md)
