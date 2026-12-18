# MONEYTRACE AI
## Complete Project Requirements, Architecture & Development Specification

### 1. PROJECT IDENTITY

**Project Name:** MoneyTrace AI

**Full Research Title:**

"MoneyTrace AI: An Explainable Multi-Agent Framework for Anti-Money Laundering Detection Using Hybrid Machine Learning and Graph Analytics"

**Project Category:** Artificial Intelligence, Financial Technology (FinTech), Anti-Money Laundering (AML), Generative AI, Large Language Models, Multi-Agent Systems.

**Academic Level:** BSCS / BSIT – 6th Semester.

**Project Type:** Individual, hardware-free software project.

**Primary Goal:**

Develop an intelligent, explainable, multi-agent anti-money laundering analysis platform that allows banks and financial investigators to upload their own transaction datasets, analyze suspicious financial activities, discover hidden transaction networks, prioritize risk alerts, and generate AI-assisted investigation reports.

The application must be a functional software prototype, not just a static dashboard or frontend demonstration.

---

# 2. CORE PROJECT CONCEPT

Money laundering involves moving money through financial transactions to conceal its illegal origin.

Traditional transaction monitoring systems often generate a large number of alerts, including false positives, making investigations time-consuming.

MoneyTrace AI will combine:

1. Machine Learning
2. Graph Analytics
3. Rule-Based Financial Pattern Detection
4. Multi-Agent AI Architecture
5. Generative AI and Large Language Models
6. Explainable Risk Assessment

The system will analyze transaction data and identify potentially suspicious behavior.

It must help investigators understand:

- Which transactions appear unusual?
- Which accounts are potentially suspicious?
- Why has a transaction been flagged?
- Are multiple accounts connected through suspicious money flows?
- Are there circular transaction patterns?
- Is money moving unusually quickly between accounts?
- Which cases should investigators review first?
- What evidence supports an alert?

IMPORTANT: MoneyTrace AI must identify suspicious patterns for further human investigation. It must never automatically declare a person guilty or claim that money laundering has been proven.

---

# 3. RESEARCH OBJECTIVES

The project must focus on all three objectives:

### Objective 1: Improve Suspicious Transaction Detection

Develop a hybrid detection approach combining machine learning, graph analytics, and financial behavior rules.

### Objective 2: Reduce False Positive Alerts

Investigate how combining multiple detection signals can help distinguish ordinary unusual transactions from stronger suspicious patterns.

### Objective 3: Multi-Agent Financial Investigation

Develop a multi-agent workflow in which specialized AI agents independently analyze transaction data and collaborate to produce explainable investigation results.

### Main Research Question

"Can a hybrid multi-agent framework combining machine learning, graph analytics, and explainable AI improve suspicious transaction detection, alert prioritization, and investigation transparency compared with individual detection approaches?"

---

# 4. TARGET USERS

The application should support:

### A. Bank Administrators
- Upload financial transaction datasets.
- View overall financial activity.
- Monitor suspicious transaction alerts.
- Review risk analytics.
- Export investigation reports.

### B. Financial Investigators
- Investigate suspicious accounts.
- Explore transaction relationships.
- Analyze money movement networks.
- Review AI-generated explanations.
- Track investigation cases.

### C. Research / Demonstration Users
- Upload public AML datasets.
- Run experiments.
- Compare detection algorithms.
- View model evaluation results.

For the academic prototype, implement a simple local authentication system with an administrator/demo-user role. Keep the architecture extensible for more advanced role-based access control.

---

# 5. COMPLETE APPLICATION MODULES

The application should include the following pages and modules.

## MODULE 1: Authentication

Create a professional login experience.

Features:
- Login page.
- Email and password fields.
- Password visibility toggle.
- Remember session option.
- Form validation.
- Logout functionality.
- Protected application routes.
- Demo login credentials documented in README.

The authentication must be functional, not decorative.

## MODULE 2: Main Dashboard / Overview

This is the primary dashboard after login.

Display:

### KPI Cards
- Total Transactions
- Total Transaction Volume
- Total Accounts Analyzed
- Suspicious Transactions
- High-Risk Accounts
- Detection Alerts

Each card should have:
- Appropriate icon.
- Large numerical value.
- Short descriptive label.
- Comparison or contextual indicator where meaningful.
- Smooth animated counter.
- Hover animation.

### Dashboard Charts
1. Transaction Volume Over Time.
2. Suspicious Transactions Trend.
3. Risk Distribution.
4. Transaction Types Distribution.
5. Detection Method Comparison.
6. Top Suspicious Accounts.

### Recent Activity
Show:
- Recent suspicious alerts.
- Account identifiers.
- Transaction amounts.
- Risk levels.
- Detection reasons.
- Timestamps.

### AI System Status
Show the operational status of:
- Data Processing Agent.
- Anomaly Detection Agent.
- Graph Analysis Agent.
- Pattern Detection Agent.
- Risk Assessment Agent.
- Investigation Agent.

The dashboard must use actual processed data from the backend. Do not hardcode fake statistics when a real dataset has been uploaded.

When no dataset is uploaded, display a professional empty state and clearly label any demonstration data.

## MODULE 3: Dataset Upload Center

This is one of the most important modules.

A bank or investigator must be able to upload their own financial transaction dataset.

Supported formats:
- CSV
- XLSX
- XLS

Features:
- Drag-and-drop upload.
- Browse files.
- File validation.
- File size validation.
- Upload progress.
- Dataset preview.
- Column detection.
- Column mapping.
- Data quality report.
- Missing-value detection.
- Duplicate transaction detection.
- Invalid amount detection.
- Date format validation.
- Data cleaning options.
- Upload history.
- Dataset selection.

### Expected Transaction Fields

The system should support common transaction fields such as:

- transaction_id
- timestamp
- sender_account
- receiver_account
- amount
- currency
- transaction_type
- sender_balance_before (optional)
- sender_balance_after (optional)
- receiver_balance_before (optional)
- receiver_balance_after (optional)
- is_laundering / label (optional)

Real-world bank datasets may use different column names.

Therefore, implement an intelligent column-mapping interface that lets the user map their own columns to the required internal fields.

Required fields:
- Transaction timestamp.
- Sender account.
- Receiver account.
- Transaction amount.

Other fields should be optional where possible.

The system must not assume that every bank uses the same CSV structure.

### Data Processing

Use Python Pandas and NumPy for:
- Reading files.
- Cleaning data.
- Normalizing column names.
- Handling missing values.
- Parsing dates.
- Validating transaction amounts.
- Removing or identifying duplicates.
- Creating derived features.

Show the user a data quality summary before analysis.

Never silently discard important records. Report excluded or invalid records and their reasons.

## MODULE 4: Transaction Explorer

Create a detailed transaction management page.

Features:
- Search transactions.
- Filter by account.
- Filter by transaction amount.
- Filter by date range.
- Filter by transaction type.
- Filter by risk level.
- Filter by suspicious status.
- Sort transaction records.
- Pagination.
- Transaction details panel.

Display columns:
- Transaction ID.
- Timestamp.
- Sender.
- Receiver.
- Amount.
- Transaction Type.
- Risk Score.
- Detection Status.

Clicking a transaction should open detailed information, including its detection reasons and related accounts.

## MODULE 5: Suspicious Accounts

Create a dedicated account intelligence page.

Display:
- Account identifier.
- Number of transactions.
- Total incoming amount.
- Total outgoing amount.
- Average transaction amount.
- Suspicious transaction count.
- Risk score.
- Risk category.

Filters:
- Low Risk.
- Medium Risk.
- High Risk.
- Search by account.
- Sort by risk score.

Clicking an account should open its detailed investigation profile.

Do not display personal identifying information unless it exists in the uploaded dataset and is genuinely needed. Prefer pseudonymous account IDs in the prototype.

## MODULE 6: Interactive Money Flow Network

This should be one of the most visually impressive modules.

Use Graph Analytics to visualize financial relationships.

Represent:
- Bank accounts as nodes.
- Transactions as directed edges.
- Transaction amounts as edge labels or weights.
- Suspicious accounts with visually distinct node styles.
- High-risk relationships with highlighted edges.

Features:
- Interactive zoom.
- Pan.
- Drag nodes.
- Select nodes.
- Select edges.
- View account details.
- View transaction details.
- Highlight connected accounts.
- Filter by transaction date.
- Filter by minimum transaction amount.
- Highlight suspicious paths.
- Identify circular transaction patterns.
- Export network visualization if feasible.

Use NetworkX in the Python backend to calculate graph properties.

The frontend may use Cytoscape.js, React Flow, or another appropriate graph visualization library.

The visualization must be generated from actual uploaded transaction data.

Do not use a decorative static network as the real analysis result.

## MODULE 7: Suspicious Pattern Detection

Implement financial behavior detection methods.

### Pattern A: Structuring

Identify potential patterns in which multiple smaller transactions are used instead of a single larger transaction.

Analyze:
- Repeated transfers.
- Transaction frequency.
- Similar amounts.
- Short time intervals.
- Account behavior.

Do not assume that every small transaction is suspicious.

### Pattern B: Rapid Fund Movement

Identify money moving through multiple accounts within unusually short periods.

Analyze:
- Transaction sequence.
- Time differences.
- Incoming and outgoing amounts.
- Connected accounts.

### Pattern C: Circular Transactions

Identify possible circular flows such as:

Account A → Account B → Account C → Account D → Account A.

Use graph cycle detection.

### Pattern D: Unusual Transaction Behavior

Identify transactions that significantly differ from the normal behavior of an account or dataset.

### Pattern E: High-Connectivity Accounts

Identify accounts that are connected to unusually large numbers of other accounts or have unusual transaction network positions.

### Pattern F: Unusual Transaction Frequency

Identify accounts with unusual bursts of incoming or outgoing transactions.

Every detected pattern must include:
- Pattern name.
- Related accounts.
- Relevant transactions.
- Detection evidence.
- Time period.
- Risk contribution.
- Explanation.

Detection thresholds must be configurable and documented. They must not be presented as universal legal thresholds.

## MODULE 8: Machine Learning Detection Engine

Use Python and Scikit-learn.

### Model A: Isolation Forest

Primary unsupervised anomaly detection model.

Use it to identify unusual transaction behavior without requiring labeled training data.

Potential input features:
- Transaction amount.
- Transaction frequency.
- Time between transactions.
- Account incoming volume.
- Account outgoing volume.
- Incoming/outgoing ratio.
- Number of counterparties.
- Other meaningful engineered features.

The model should output:
- Anomaly score.
- Anomaly classification.
- Relevant feature information where possible.

### Model B: Random Forest

Optional supervised model.

Use this only when a dataset contains sufficiently reliable labeled examples.

It can classify transactions using available labels.

Display appropriate evaluation metrics when labels exist.

If the uploaded dataset has no labels, clearly explain that supervised evaluation is unavailable. Do not fabricate classification accuracy.

### Model C: Hybrid Detection

Combine:
- Machine learning anomaly results.
- Graph analysis findings.
- Financial pattern detection results.

This combined approach will form the main MoneyTrace AI detection framework.

Compare:
1. Rule-based detection.
2. Machine-learning-only detection.
3. Graph-based detection.
4. Hybrid detection.

Document the fusion method and configurable weights.

Avoid presenting uncalibrated anomaly scores as probabilities.

## MODULE 9: Risk Assessment Engine

Every analyzed transaction and account should receive an explainable risk assessment.

Use a score from 0 to 100.

Suggested presentation:
- 0–29: Low Risk.
- 30–69: Medium Risk.
- 70–100: High Risk.

These are initial prototype thresholds and must be configurable. They are not regulatory standards.

Risk scoring should consider:
- ML anomaly score.
- Graph risk indicators.
- Pattern detection evidence.
- Transaction behavior.
- Relevant account-level features.

The system should show:
- Final risk score.
- Risk category.
- Contributing detection signals.
- Evidence supporting the score.
- Confidence or uncertainty information where available.

The score must be transparent and reproducible.

Avoid double-counting correlated detection signals.

## MODULE 10: Multi-Agent AI Investigation System

This is a major research contribution of MoneyTrace AI.

Implement specialized agents with clearly defined responsibilities.

### AGENT 1: Data Processing Agent

Responsibilities:
- Inspect uploaded data.
- Validate columns.
- Identify missing values.
- Detect invalid records.
- Prepare cleaned transaction data.
- Generate data quality summaries.

### AGENT 2: Anomaly Detection Agent

Responsibilities:
- Run Isolation Forest.
- Run Random Forest when labeled data is available.
- Identify anomalous transactions.
- Return anomaly scores and evidence.

### AGENT 3: Graph Analysis Agent

Responsibilities:
- Build a financial transaction graph.
- Analyze connected accounts.
- Identify unusual money flow paths.
- Detect possible circular transactions.
- Calculate relevant graph indicators.

### AGENT 4: Pattern Detection Agent

Responsibilities:
- Analyze structuring patterns.
- Identify rapid fund movement.
- Detect unusual transaction frequency.
- Find unusual financial behavior.

### AGENT 5: Risk Assessment Agent

Responsibilities:
- Receive results from other agents.
- Combine relevant risk signals.
- Generate transparent risk scores.
- Prioritize suspicious cases.
- Explain why a case received its risk category.

### AGENT 6: Investigation and Reporting Agent

Responsibilities:
- Receive structured findings.
- Generate understandable investigation summaries.
- Explain suspicious transaction patterns.
- Summarize connected accounts.
- Prepare investigator-friendly reports.
- Answer questions about the available analysis evidence.

### Multi-Agent Workflow

The complete workflow should be:

1. User uploads a transaction dataset.
2. Data Processing Agent validates and prepares the data.
3. Anomaly Detection Agent analyzes transactions.
4. Graph Analysis Agent analyzes financial relationships.
5. Pattern Detection Agent searches for suspicious patterns.
6. Risk Assessment Agent combines the evidence.
7. Investigation Agent creates an understandable report.
8. Results appear in the dashboard and investigation center.

Agents must communicate using structured data and documented interfaces.

Implement actual backend agent orchestration. Do not create six fake UI labels and claim that a multi-agent system has been implemented.

For the first version, agents may be Python services/classes coordinated by a central orchestrator. Use an LLM only where natural-language reasoning or report generation adds value.

## MODULE 11: AI Investigation Center

Create a professional AI investigation workspace.

Features:
- Select suspicious account.
- Select suspicious transaction.
- Start AI investigation.
- View agent execution status.
- View findings from each agent.
- View connected accounts.
- View suspicious paths.
- View risk score.
- Generate investigation summary.
- Ask questions about the analysis.
- Generate a final report.

Example questions:
- Why was this transaction flagged?
- Which accounts are connected to this suspicious account?
- What suspicious patterns were identified?
- Why is this account classified as high risk?
- Show the evidence behind this risk score.
- Summarize the movement of funds.

### LLM Requirements

Use a configurable LLM provider, such as Gemini or another supported API.

Store API keys in environment variables.

Never expose API keys in frontend code.

The LLM must receive structured analysis results and explain them in understandable language.

The LLM must not independently invent transaction records, risk scores, evidence, or account relationships.

If the LLM API is unavailable, the application must still perform detection and provide template-based investigation summaries.

Clearly distinguish factual findings from AI-generated interpretations.

## MODULE 12: Risk Analytics

Create a dedicated analytics page.

Display:
- Risk distribution.
- Suspicious transaction trends.
- Account risk distribution.
- Detection method comparison.
- Transaction volume trends.
- Most frequent suspicious patterns.
- High-risk network statistics.
- Model evaluation results where labels exist.

Provide date filters and dataset filters.

Charts must update according to the selected dataset and filters.

## MODULE 13: Reports and Exports

Allow investigators to generate reports.

Report types:
- Transaction Analysis Report.
- Suspicious Account Report.
- Network Investigation Report.
- AI Investigation Summary.
- Dataset Quality Report.
- Model Evaluation Report.

Export formats:
- PDF.
- CSV.

A report should contain:
- Report title.
- Dataset information.
- Generation timestamp.
- Relevant account or transaction identifiers.
- Risk scores.
- Detection methods.
- Findings and evidence.
- AI-generated explanation, clearly labeled.
- Investigation disclaimer.

Provide report download functionality.

## MODULE 14: Settings

Include:
- User profile.
- LLM provider configuration status.
- Dataset preferences.
- Detection threshold settings.
- Risk threshold configuration.
- Application information.
- Logout.

Do not store API keys in browser local storage or source code.

---

# 6. DATASET REQUIREMENTS

The project must support both public research datasets and user-uploaded datasets.

Recommended datasets:

### A. PaySim
A synthetic mobile money transaction dataset suitable for experimenting with transaction fraud patterns.

### B. IBM AML Research Dataset
Investigate the available IBM AML synthetic transaction research datasets and their formats.

### C. AMLSim
A synthetic anti-money laundering dataset generator suitable for generating transaction networks and suspicious behavior patterns.

Use one appropriate public dataset as the primary research dataset and optionally use another for additional evaluation.

IMPORTANT:
- Verify the actual dataset source and license.
- Do not invent dataset statistics.
- Do not assume every dataset contains the same columns.
- Clearly document which dataset is used.
- Keep the system compatible with bank-provided CSV/Excel files.
- Do not require confidential real banking data for the university demonstration.

Provide a clearly labeled synthetic demonstration dataset so the application can be tested immediately.

---

# 7. RESEARCH AND MODEL EVALUATION

The application should include a research evaluation module.

Where reliable ground-truth labels are available, calculate:

- Accuracy.
- Precision.
- Recall.
- F1 Score.
- Confusion Matrix.
- False Positive Rate.
- False Negative Rate.

Compare:

1. Rule-Based Baseline.
2. Isolation Forest.
3. Graph-Based Detection.
4. Hybrid ML + Graph Detection.

If the dataset supports supervised learning, additionally evaluate Random Forest.

Use a suitable train/test strategy and prevent data leakage. Prefer time-aware evaluation where appropriate.

Explain the limitations of synthetic datasets and the difference between research performance and real-world banking performance.

Do not invent performance improvements or display made-up accuracy figures.

The research module should show actual measured results from experiments.

---

# 8. TECHNOLOGY STACK

Use the following recommended architecture.

## Frontend

- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- Framer Motion or Motion for React.
- Lucide React icons.
- Recharts for charts.
- Cytoscape.js or another appropriate library for transaction network visualization.
- React Router for navigation.

## Backend

- Python.
- FastAPI.
- Pandas.
- NumPy.
- Scikit-learn.
- NetworkX.
- Pydantic.
- SQLAlchemy.

## Database

- SQLite for the academic prototype.
- Design the database layer so PostgreSQL can be adopted later.

## AI / LLM

- Google Gemini API or another configurable LLM provider.
- Optional LangChain if it provides genuine value.
- Python-based multi-agent orchestration.

## File Processing

- Pandas.
- OpenPyXL.
- CSV processing utilities.

## Report Generation

- ReportLab or another reliable PDF generation library.

Use compatible, maintained package versions.

---

# 9. BACKEND ARCHITECTURE

Organize the backend into separate modules.

Suggested structure:

backend/
    app/
        main.py
        core/
            config.py
            security.py
        api/
            routes/
                auth.py
                datasets.py
                transactions.py
                accounts.py
                analysis.py
                agents.py
                reports.py
                analytics.py
        database/
            connection.py
            models.py
        services/
            upload_service.py
            preprocessing_service.py
            transaction_service.py
            risk_service.py
            report_service.py
        ml/
            feature_engineering.py
            isolation_forest.py
            random_forest.py
            evaluation.py
            hybrid_detector.py
        graph/
            graph_builder.py
            cycle_detection.py
            network_analysis.py
            suspicious_paths.py
        patterns/
            structuring.py
            rapid_transfers.py
            circular_flows.py
            unusual_frequency.py
        agents/
            orchestrator.py
            data_processing_agent.py
            anomaly_detection_agent.py
            graph_analysis_agent.py
            pattern_detection_agent.py
            risk_assessment_agent.py
            investigation_agent.py
        schemas/
        tests/
    requirements.txt
    .env.example

Adjust the structure if necessary, but keep concerns separated and code maintainable.

---

# 10. FRONTEND ARCHITECTURE

Suggested structure:

frontend/
    src/
        components/
            layout/
            dashboard/
            charts/
            tables/
            upload/
            network/
            investigation/
            common/
        pages/
            Login.tsx
            Dashboard.tsx
            UploadCenter.tsx
            Transactions.tsx
            SuspiciousAccounts.tsx
            MoneyFlowNetwork.tsx
            PatternDetection.tsx
            InvestigationCenter.tsx
            RiskAnalytics.tsx
            Reports.tsx
            Settings.tsx
        services/
            api.ts
            auth.ts
        hooks/
        contexts/
        types/
        utils/
        App.tsx
        main.tsx

Use reusable components and a consistent design system.

---

# 11. UI / UX DESIGN REQUIREMENTS

IMPORTANT: The visual design is a major project requirement.

I have provided three visual design references:

Reference 1:
https://chatgpt.com/s/i_6b23be5df1dc81918a7483f6f8fd2a07

Reference 2:
https://chatgpt.com/s/i_6b23be6740d48191bc5dabb4580ad2e7

Reference 3:
https://chatgpt.com/s/i_6b23be7068e4819194a3d9d6723eb439

Treat these references as the visual source of truth.

Before implementing the UI, inspect the reference designs and reproduce their visual language as closely as possible.

Match:
- Overall layout.
- Sidebar structure.
- Navigation.
- Header.
- Card design.
- Typography.
- Font sizes.
- Spacing.
- Border radius.
- Shadows.
- Gradients.
- Colors.
- Icons.
- Charts.
- Tables.
- Hover states.
- Animations.
- Responsive behavior.

Do not replace the reference design with a generic dashboard template.

If the reference links cannot be accessed, ask me to provide screenshots. Do not guess what the references look like.

### General Visual Direction

Use a premium enterprise financial intelligence aesthetic.

The preferred palette is:

- Midnight Navy: #080F1E
- Deep Navy: #0B1425
- Dark Card Blue: #111D32
- Electric Blue: #1769FF
- Teal: #16C7B4
- Gold: #F2B84B
- Primary Text: #F5F7FA
- Secondary Text: Muted Blue-Gray

These are fallback project colors if the references do not specify exact values.

Strictly avoid:
- Generic white dashboards.
- Plain light-mode layouts.
- Unstyled default HTML elements.
- Excessively bright neon effects.
- Inconsistent colors across pages.
- Static charts pretending to be live data.

### Animations

Implement polished and purposeful animations:

- Smooth page transitions.
- Sidebar transitions.
- Animated KPI counters.
- Card hover effects.
- Chart entrance animations.
- Smooth modal transitions.
- Upload progress animation.
- Agent execution status animations.
- Interactive graph node and edge effects.
- Loading skeletons.
- Toast notifications.
- Button interaction states.

Use Framer Motion where appropriate.

Animations must be smooth and professional, not distracting.

### Responsive Design

The application should work on:
- Desktop.
- Laptop.
- Tablet.
- Mobile.

Prioritize the desktop banking dashboard experience while ensuring other screen sizes remain usable.

---

# 12. FUNCTIONALITY REQUIREMENTS

Every visible control must have a real purpose.

The following must work:

- Login and logout.
- Sidebar navigation.
- Page routing.
- Dataset upload.
- CSV and Excel parsing.
- Column mapping.
- Data validation.
- Dataset preview.
- Analysis execution.
- Machine learning detection.
- Graph generation.
- Pattern detection.
- Risk scoring.
- Transaction search and filters.
- Account search and filters.
- Interactive network exploration.
- AI investigation.
- Report generation.
- PDF download.
- CSV export.
- Settings.
- Error messages.
- Loading indicators.
- Empty states.
- Success notifications.

Do not create buttons that do nothing.

Do not display fake agent activity when no agent has executed.

Do not use hardcoded sample statistics as if they were real uploaded dataset results.

Use sample data only when clearly labeled as demonstration data.

---

# 13. DATABASE DESIGN

Design suitable database tables, including:

### Users
- id
- name
- email
- password_hash
- role
- created_at

### Datasets
- id
- filename
- upload_time
- record_count
- status
- owner_id
- processing_summary

### Transactions
- id
- dataset_id
- transaction_id
- timestamp
- sender_account
- receiver_account
- amount
- currency
- transaction_type
- label (nullable)

### Accounts
- id
- dataset_id
- account_identifier
- transaction_count
- incoming_volume
- outgoing_volume
- risk_score
- risk_category

### Detection Results
- id
- dataset_id
- transaction_id
- anomaly_score
- risk_score
- detection_method
- evidence
- created_at

### Investigation Cases
- id
- dataset_id
- account_identifier
- risk_score
- status
- findings
- generated_report
- created_at

### Agent Runs
- id
- dataset_id
- agent_name
- status
- result
- started_at
- completed_at

### Audit Logs
- id
- user_id
- action
- dataset_id
- timestamp

Use proper foreign keys and indexes where useful.

Avoid duplicating large transaction datasets unnecessarily.

---

# 14. SECURITY AND PRIVACY

Even though this is an academic prototype, implement sensible security practices.

Requirements:
- Hash passwords securely.
- Validate uploaded files.
- Restrict accepted file types.
- Enforce upload size limits.
- Validate and sanitize input.
- Use parameterized database operations through the ORM.
- Store API keys in environment variables.
- Never expose secrets in frontend code.
- Isolate datasets by owner where applicable.
- Avoid logging sensitive transaction details.
- Add audit logging for important actions.
- Provide a way to delete uploaded datasets.
- Do not claim regulatory certification or production-bank readiness.

For a real bank deployment, additional security, access control, encryption, governance, infrastructure, and regulatory review would be required.

---

# 15. API REQUIREMENTS

Create REST API endpoints using FastAPI.

Suggested endpoints:

Authentication:
- POST /api/auth/login
- POST /api/auth/logout
- GET /api/auth/me

Datasets:
- POST /api/datasets/upload
- GET /api/datasets
- GET /api/datasets/{dataset_id}
- GET /api/datasets/{dataset_id}/preview
- DELETE /api/datasets/{dataset_id}

Analysis:
- POST /api/analysis/{dataset_id}/run
- GET /api/analysis/{dataset_id}/status
- GET /api/analysis/{dataset_id}/results

Transactions:
- GET /api/transactions
- GET /api/transactions/{transaction_id}

Accounts:
- GET /api/accounts
- GET /api/accounts/{account_id}

Network:
- GET /api/network/{dataset_id}

Patterns:
- GET /api/patterns/{dataset_id}

Agents:
- POST /api/agents/{dataset_id}/investigate
- GET /api/agents/{dataset_id}/status

Analytics:
- GET /api/analytics/{dataset_id}

Reports:
- POST /api/reports/generate
- GET /api/reports
- GET /api/reports/{report_id}/download

Adapt endpoints as needed. Use pagination, validation, clear error responses, and appropriate HTTP status codes.

---

# 16. ERROR HANDLING AND PERFORMANCE

The application must handle:
- Invalid files.
- Unsupported file formats.
- Missing required columns.
- Empty datasets.
- Invalid timestamps.
- Negative or invalid transaction amounts.
- Duplicate transaction IDs.
- Very large uploads.
- Missing LLM API keys.
- LLM API failures.
- ML model failures.
- Graph processing errors.
- Database errors.
- Network interruptions.

Show meaningful error messages to users.

For larger datasets:
- Avoid loading everything into the browser.
- Use backend pagination.
- Process data efficiently.
- Consider background tasks for lengthy analyses.
- Show actual analysis progress and status.

Do not freeze the entire UI while processing large files.

---

# 17. TESTING REQUIREMENTS

Create tests for:

### Backend
- Authentication.
- File upload.
- File validation.
- Data preprocessing.
- Column mapping.
- Isolation Forest.
- Random Forest when labels exist.
- Graph construction.
- Cycle detection.
- Pattern detection.
- Risk scoring.
- API responses.
- Report generation.

### Frontend
- Navigation.
- Login form.
- Upload workflow.
- Filters.
- Analysis status.
- Error states.
- Report downloads.

### End-to-End Workflow

Test this complete scenario:

1. User logs in.
2. User uploads a valid CSV dataset.
3. System previews the uploaded transactions.
4. User confirms column mapping.
5. Data Processing Agent validates the dataset.
6. User starts analysis.
7. ML model detects anomalies.
8. Graph engine identifies suspicious relationships.
9. Pattern Detection Agent finds potential suspicious patterns.
10. Risk Assessment Agent generates explainable scores.
11. Investigation Agent creates an investigation summary.
12. Dashboard displays the real results.
13. User opens a suspicious account.
14. User explores its network.
15. User generates and downloads a PDF report.

This workflow must work end to end.

---

# 18. DEMONSTRATION EXPERIENCE

Create a ready-to-use demonstration experience.

Provide a synthetic sample dataset with:
- Multiple accounts.
- Incoming and outgoing transactions.
- Different transaction amounts.
- Different timestamps.
- Normal transaction behavior.
- Potentially suspicious patterns.
- Some labeled examples if needed for supervised experiments.

Clearly label synthetic records as demonstration data.

The application should allow a user to load the sample dataset with one action, then run the complete analysis.

This is important for university project demonstrations.

---

# 19. PROJECT DOCUMENTATION

Create a complete README.md containing:

- Project introduction.
- Research problem.
- Objectives.
- Features.
- System architecture.
- Technology stack.
- Installation instructions.
- Environment setup.
- Backend startup.
- Frontend startup.
- Database setup.
- Dataset instructions.
- Sample login credentials.
- How to upload data.
- How to run analysis.
- How to generate reports.
- LLM API configuration.
- Testing instructions.
- Limitations.
- Future improvements.

Also create:
- .env.example
- requirements.txt
- package.json
- Database initialization instructions.
- API documentation.
- Architecture diagram.
- Multi-agent workflow diagram.
- Research evaluation documentation.

Never commit real API keys or passwords.

---

# 20. IMPLEMENTATION STRATEGY

Build the application in phases.

### PHASE 1: Project Foundation
- Inspect the existing repository.
- Identify existing code and preserve useful work.
- Set up frontend and backend.
- Set up database.
- Establish frontend/backend communication.
- Implement authentication.

### PHASE 2: Visual Design
- Inspect the three reference designs.
- Implement the complete visual design system.
- Build sidebar and header.
- Build all page layouts.
- Implement responsive design.
- Implement animations.
- Verify design consistency across pages.

Do not settle for a generic dashboard.

### PHASE 3: Dataset Management
- Implement CSV and Excel uploads.
- Implement column mapping.
- Implement validation.
- Implement data preview.
- Implement preprocessing.
- Save datasets in the database.

### PHASE 4: Detection Engine
- Implement feature engineering.
- Implement Isolation Forest.
- Implement optional Random Forest.
- Implement financial behavior rules.
- Implement NetworkX graph analytics.
- Implement suspicious pattern detection.
- Implement explainable risk scoring.

### PHASE 5: Multi-Agent System
- Implement all six agents.
- Implement central orchestration.
- Implement structured agent communication.
- Implement agent execution tracking.
- Implement investigation summaries.

### PHASE 6: Complete Application Features
- Connect dashboard to backend.
- Implement transaction explorer.
- Implement suspicious accounts.
- Implement money flow network.
- Implement risk analytics.
- Implement reports and exports.
- Implement settings.

### PHASE 7: Testing and Finalization
- Test the entire workflow.
- Fix bugs.
- Verify all controls.
- Verify responsive design.
- Test sample dataset.
- Verify actual analysis results.
- Complete README and setup instructions.

---

# 21. IMPORTANT DEVELOPMENT RULES FOR CODEX

1. First inspect the entire existing repository before changing files.
2. Do not delete existing working code without a clear reason.
3. Do not generate only a frontend mockup.
4. Do not use hardcoded values as real analysis results.
5. Do not create decorative buttons with no functionality.
6. Do not claim that an AI agent has run when it has not.
7. Keep the backend modular and maintainable.
8. Keep frontend components reusable.
9. Use proper TypeScript types.
10. Handle errors and loading states.
11. Connect every page to the correct backend data.
12. Use environment variables for secrets.
13. Do not fabricate model accuracy or research results.
14. Clearly distinguish synthetic demonstration data from real uploaded data.
15. Keep the interface consistent with the provided design references.
16. Prioritize a complete working application over unnecessary complexity.
17. Run tests and verify important workflows after implementation.
18. Do not stop after generating the first dashboard page.
19. Maintain a DEVELOPMENT_PROGRESS.md file and update it after completing each phase.
20. Do not claim a feature is complete until it has been implemented and tested.

If a requirement is ambiguous, inspect the repository and existing design references first. Ask me only when a genuinely necessary decision cannot be made safely.

---

# 22. FINAL ACCEPTANCE CRITERIA

MoneyTrace AI will be considered complete when:

- The application runs locally.
- Frontend and backend communicate correctly.
- Authentication works.
- Users can upload their own CSV and Excel datasets.
- Different column names can be mapped.
- Dataset validation and preprocessing work.
- Isolation Forest detection works.
- Random Forest works when labeled data is available.
- Graph analytics work on actual transactions.
- Suspicious patterns can be detected.
- Risk scores have explainable evidence.
- All six agents execute through a real orchestration workflow.
- AI investigation reports work.
- The interactive financial network works.
- Analytics reflect real analysis results.
- PDF and CSV exports work.
- All visible controls are functional.
- The complete interface follows the provided visual references.
- Animations and responsive behavior work.
- Sample demonstration data is available.
- Tests and documentation are included.

### FINAL PRODUCT VISION

MoneyTrace AI should look and feel like a professional financial intelligence platform that could be demonstrated to a bank's compliance or financial investigation team.

It must combine a premium enterprise user experience with a genuinely functional AI/ML backend.

The most important priorities are:

1. A professional, reference-matched user interface.
2. Real CSV/Excel dataset upload and processing.
3. Working hybrid ML and graph-based suspicious activity detection.
4. A genuine six-agent investigation workflow.
5. Explainable and evidence-based risk assessment.
6. Working reports, analytics, and complete end-to-end functionality.

Build MoneyTrace AI as a complete, maintainable, testable academic research prototype—not merely a visual demo.