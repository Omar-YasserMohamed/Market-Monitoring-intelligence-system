# ==============================================================================
# Git Branching Strategy & Workflow Guide (2-Person Team)
# Project: Restaurant Chain Monitoring & Analytics Platform
# ==============================================================================

## 1. Branch Structure
- `main`: Production-ready code ONLY. Protected branch. No one pushes directly to main.
- `feature/<name>`: Dedicated branch for each team member's domain.

### Official Team Branches:
- `feature/lakehouse-etl` -> Person 1 (Omar: Bronze Ingestion, Spark Silver/Gold ETL, Quality Tests)
- `feature/dwh-bi`        -> Person 2 (PostgreSQL Star Schema, Idempotent Loader, Airflow, BI Dashboards)

---

## 2. Daily Workflow for Each Team Member (3 Simple Steps)

### Step 1: Switch to your branch before writing code
```bash
# Example for Person 1:
git checkout -b feature/lakehouse-etl
```

### Step 2: Save your work locally and push to your branch
```bash
git add .
git commit -m "feat: describe what you added in one sentence"
git push -u origin feature/lakehouse-etl
```

### Step 3: Merging into `main` (Pull Request)
1. Go to GitHub in your browser.
2. Click **Compare & pull request**.
3. Have your teammate review and click **Merge**.
4. Both members update their local `main`:
```bash
git checkout main
git pull origin main
```

---

## 3. Golden Commit Rules
1. Never commit `.env` files, passwords, or personal credentials.
2. Never commit large data dumps (`.parquet`, `.csv`, `.json` data files). Keep raw/processed lake data local or in shared storage.
3. Keep commit messages concise and informative (e.g., `feat: add spark bronze to silver job`, `fix: handle null status notes`).
