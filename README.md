# Product Pricing & Competitor Analysis

An educational analytics project that explores product prices, discounts, ratings and simulated sales across categories and competitors. The project includes a modular Python data pipeline, an interactive Streamlit portal and a Power BI report project.

> **Data disclaimer:** The included dataset is synthetic demonstration data. Product observations, competitors, prices, discounts, ratings, review counts, units sold and revenue are simulated. They are not live market data and must not be presented as actual market findings. Correlation does not prove causation.

## Project contents

- \`app.py\`: backward-compatible launcher that delegates to the authenticated portal.
- \`portal.py\`: Streamlit portal entry point and navigation.
- \`portal_auth.py\`: SQLite account registration, password hashing, login sessions and usage metrics.
- \`pages/\`: portal home, login/signup, interactive analytics and Power BI pages.
- \`src/\`: modular scripts for data generation, preprocessing, analysis, KPI calculation and visualizations.
- \`data/raw/\`: generated synthetic input data.
- \`data/processed/\`: cleaned dataset and cleaning report.
- \`outputs/analysis/\`: analysis summaries and KPI tables.
- \`outputs/visualizations/\`: generated static charts.
- \`Power_BI FINAL/\`: Power BI project files.

## Requirements

- Python 3.10 or newer
- The packages listed in \`requirements.txt\`

## Run locally on Windows PowerShell

Open PowerShell in the repository folder:

\`\`\`powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run portal.py
\`\`\`

Open the local URL printed by Streamlit, normally \`http://localhost:8501\`. Create an account from the Login / Signup page before opening the protected dashboards.

The supported application entry point is \`portal.py\`. Running \`app.py\` also delegates to the portal.

## Portal accounts and usage metrics

The portal stores accounts and session history in a local SQLite database named \`portal.db\`. This file is ignored by Git and is created automatically the first time the portal starts.

- Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes, not plain text.
- A portal visit is recorded once per successful login. Refreshing a page does not create another visit.
- Unique visitors counts distinct registered accounts that have logged in. It does not verify distinct real-world people.
- Active sessions are sessions with activity in the last 3 minutes.
- Daily and 7-day visit metrics use UTC.
- Sessions have a maximum lifetime of 12 hours from login. The portal heartbeat keeps an open browser session visible in the active-session metric.

For a custom database location, set \`PORTAL_DB_PATH\` before launching Streamlit. Example:

\`\`\`powershell
$env:PORTAL_DB_PATH = "D:\\app-data\\portal.db"
python -m streamlit run portal.py
\`\`\`

**Hosting note:** The default SQLite file is suitable for local development and a single persistent local instance. Before hosting, configure a writable persistent disk and set \`PORTAL_DB_PATH\` to that disk. If the hosting platform has an ephemeral filesystem, accounts and visit history can be lost when the instance restarts. For multi-instance production hosting, use a managed database such as PostgreSQL rather than a local SQLite file.

## Re-run the data and analysis pipeline

Run these commands from the project root when you want to regenerate the synthetic dataset and outputs:

\`\`\`powershell
python -m src.data_generator
python -m src.preprocessing
python -m src.analysis
python -m src.visualization
python -m src.kpi
python -m src.required_visualizations
\`\`\`

The generator recreates the raw CSV using the configured random seed. The later modules recreate the cleaned dataset, analysis outputs, KPI tables and charts.

## Run tests

The portal authentication and usage-metric tests use Python's standard \`unittest\` library:

\`\`\`powershell
python -m unittest discover -s tests -v
\`\`\`

## Power BI

The Power BI report is maintained in \`Power_BI FINAL/\`. The portal's Power BI page can open a published report when the \`POWERBI_REPORT_URL\` environment variable is configured. Publishing and access permissions must be configured in Power BI Service separately.

## Current scope

The project currently includes the synthetic data pipeline, interactive Streamlit analytics, account registration and login, portal navigation, aggregate visitor/session metrics and a Power BI report project. Hosting and persistent production database configuration remain deployment tasks.
