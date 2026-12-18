# Workspace and export guide

- **Overview** shows the selected dataset's saved run, volume by currency, risk distribution, transaction activity, flagged results and stage status. Volume series use one currency at a time.
- **Transactions** supports search, account, transaction type, amount, date, risk band and status filters. Sort by score, newest timestamp or face amount. Open evidence, or use Investigate to preselect the record in Investigation Center.
- **Suspicious Accounts** supports account search, risk filtering and sorting. Account profiles show incoming, outgoing and average amounts grouped by currency. Open the account's network or investigation from that row.
- **Money Flow Network** shows actual accounts and directed transfers. Drag nodes, pan, zoom, select a node or edge, and highlight a recorded circular or rapid-movement path from the evidence dropdown. Filters narrow by account, UTC date range and face amount. Nodes and edges are bounded to the 400 highest-risk matches, and an evidence path can be highlighted when its full set of edges is visible. **Save PNG** exports the current viewport.
- **Risk Analytics** lets you pick an imported dataset and apply a date range to measures from its last completed run. Evaluation metrics continue to describe the full saved run's chronological holdout. See [research evaluation](research-evaluation.md) for the protocol.
- **Reports** generates Transaction Analysis, Suspicious Account, Network Investigation, AI Investigation Summary, Dataset Quality and Model Evaluation reports. For an investigation summary, choose a saved case. Other analysis report types use the latest completed run. Dataset quality reports are available after import. PDF exports include up to 200 source items, and CSV up to 10,000. Generated files are stored with the dataset and belong to its owner.
- **Settings** shows the profile, provider state and active dataset. Detection thresholds and weights apply to future runs, so earlier results and cases stay reproducible.

The workspace uses the [Cytoscape.js graph API](https://js.cytoscape.org/), [Recharts responsive charts](https://recharts.github.io/en-US/api/ResponsiveContainer/) and [ReportLab PDF generation](https://docs.reportlab.com/reportlab/userguide/ch1_intro/).

## Dashboard risk intelligence

AI Risk Intelligence shows the saved analysis agent summary and leading evidence patterns. Recent Alerts sorts flagged transfers by their transaction timestamp. Risk Countries ranks countries by the count of flagged transactions involving an endpoint in that country. Each transaction counts once per country. The same cross-border transfer can contribute to two countries. Map the optional sender and receiver country fields when importing CSV or Excel to enable the country ranking. The built-in demo uses explicitly fictional country assignments.
