# ==============================================================================
# Git Workflow Guide (Solo Project)
# Project: Restaurant Chain Monitoring & Analytics Platform
# ==============================================================================

## 1. Branch Structure
- `main`: Production-ready code ONLY. Protected branch. No one pushes directly to main.
- `feature/<name>`: Working branch for project changes before review and merge.

### Current Working Branch
- `feature/lakehouse-etl` -> Omar (lakehouse, MySQL DWH, loader, views, and BI)

---

## 2. Project Workflow (3 Simple Steps)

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
1. Open the repository hosting page.
2. Click **Compare & pull request**.
3. Review the diff and merge when it is ready.
4. Update the local `main`:
```bash
git checkout main
git pull origin main
```

---

## 3. Golden Commit Rules
1. Never commit `.env` files, passwords, or personal credentials.
2. Never commit large data dumps (`.parquet`, `.csv`, `.json` data files). Keep raw/processed lake data local or in shared storage.
3. Keep commit messages concise and informative (e.g., `feat: add spark bronze to silver job`, `fix: handle null status notes`).
