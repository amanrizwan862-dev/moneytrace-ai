# Multi-agent investigation workflow

## Use the Investigation Center

1. Select an imported dataset and choose **Run analysis** from Overview or Investigation Center.
2. Open **Investigation Center**. The Agent execution panel shows queue, start and terminal states stored for that run. To see agent history for an earlier Phase 4 result, run the dataset again.
3. Choose Transaction or Account, select a scored subject, and click **Start investigation**. The saved case includes the score, cited findings, recorded transaction references, connected accounts, and a short review summary.
4. Ask about the risk score, reasons, counterparties or movement of funds. Answers retrieve evidence from the saved case. Mark the case reviewed when you finish.

## Execution and contracts

```mermaid
flowchart LR
    D[Data Processing] --> A[Anomaly Detection]
    D --> G[Graph Analysis]
    D --> P[Pattern Detection]
    A --> R[Risk Assessment]
    G --> R
    P --> R
    R --> I[Investigation and Reporting]
    I --> S[(Completed analysis and case evidence)]
```

The worker schedules the stages sequentially. Specialized stages consume the same chronological transaction snapshot and produce separate typed results. Data Processing adds import-quality context. Anomaly Detection fits Isolation Forest and prepares eligible chronological Random Forest evaluation. Graph Analysis computes topology, time-ordered cycles and connectivity. Pattern Detection independently checks transfer behaviors, including rapid movement. Risk Assessment combines the output and prepares measured comparisons. Investigation and Reporting generates a dataset summary from the fused findings.

Each stage records its real start and finish time. A failed stage records its status and later queued stages are skipped. Only a fully completed run publishes the new results. Failed runs can be retried. Runs interrupted for over 30 minutes can be replaced. A case references the completed run it used, so a later run does not rewrite case evidence. Deleting a dataset removes its runs, stage rows, and cases.

## Optional Gemini guidance

Case summaries and questions work with the local evidence provider by default. Set `MONEYTRACE_GEMINI_API_KEY`, `MONEYTRACE_GEMINI_MODEL`, and `MONEYTRACE_GEMINI_ALLOW_EXTERNAL=true` in the server's `backend/.env` to enable the optional provider. Choose a model with structured output support and restart the backend after changing the settings. Each investigation requires the Gemini checkbox to request outside processing. Only generated evidence IDs, signal types, and allowed review actions are sent. The service validates the selected IDs and actions against the case before presenting the result. Timeouts, invalid responses or missing configuration use the local evidence summary. [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output) · [Gemini keys](https://ai.google.dev/gemini-api/docs/api-key)

The application separates factual scores and evidence from review guidance. Scores support human review, and any decision about wrongdoing belongs to qualified investigators. API integration tests use mocked Gemini responses. Live Gemini 3.5 Flash-Lite was verified in an isolated synthetic investigation, including validating evidence IDs and reading back the saved report. Gemini 3.8 Flash returned HTTP 503 in the initial request, and the local guidance fallback worked.
