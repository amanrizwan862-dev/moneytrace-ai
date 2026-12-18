# Populated design review

The [three archived references](design-references/README.md) guided the updated MoneyTrace AI screens. These captures use the bundled synthetic dataset of 138 transfers with saved backend analysis. Desktop captures use a 1440 × 1000 viewport. Phone captures use 390 × 844.

| Reference area | Application capture | Design details |
| --- | --- | --- |
| Overview | [Desktop](design-verification/overview-desktop.png) and [phone](design-verification/overview-phone.png) | Navy command center, compact sidebar and segmented navigation, five KPI cards, dotted transfer density, teal activity markers, risk legend and transfer filter, risk ring, country and account rankings, recent alerts, volume and AI Risk Intelligence |
| Investigation | [Highlighted path](design-verification/network-desktop.png) | Blue grid, cyan account outlines, amber transfer paths, left-side evidence controls, selectable path steps and transfer amounts |
| Risk analytics | [Desktop](design-verification/analytics-desktop.png) and [phone](design-verification/analytics-phone.png) | Slate chart panels, date filters, range totals, teal transaction volume, coral flagged trends, risk distributions and model evaluation |

The overview preview shows up to 72 actual transfers returned by the network endpoint. It includes the highest-risk transfers and samples from the remaining results. The preview groups accounts by observed transfers and places teal halos on active accounts within each group. Risk colours show account bands. The dataset has no geographic coordinates. The flagged-only view filters the loaded transfers before drawing the preview.

The isolated verification run passed 24 backend tests, 2 frontend tests, 8 Edge tests and the production build. The browser checks the network preview, phone-width overflow, selection from a highlighted evidence path, keyboard drawer focus and reduced-motion loading. The capture workflow is in `frontend/tests/design.spec.ts`.


The desktop Overview now uses an edge-to-edge navigation shell, five KPI tiles, a summary row, side-by-side flagged and recent transaction tables, and four compact analytics panels. The search box opens the transaction explorer with the submitted query. Money Flow keeps the account cluster view and includes a zoomable globe with automatic rotation and manual turn controls. The globe projects a dotted rendering of Natural Earth 1:110m land outlines using release 5.1.2. Account clusters use transfer links. The built-in demo shows selectable account markers at illustrative map positions. The marker details use saved account risk and linked transfer counts. Other datasets with no location information show the basemap without location markers. [Natural Earth land data](https://www.naturalearthdata.com/downloads/110m-physical-vectors/110m-land/)

[Desktop world-map capture](design-verification/overview-world-map.png)
