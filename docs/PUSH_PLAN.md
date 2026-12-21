# Pushing to GitHub, one day at a time

The portal asks for a public repo created after 21 Dec with commits across the 5 days. Everything is already built and tested here, so the simplest honest path is to push it in the same order it was built, one part a day, and to read each part before you push it so you can explain it in the walkthrough.

## Day 1 (21 or 22 Dec): data and cleaning

Create a new **public** repo on GitHub named `zippto-night-owl` (no README, no .gitignore). Then, inside this folder:

```bash
git init -b main
git add .gitignore requirements.txt Makefile data/raw sql/01_staging.sql sql/02_clean.sql sql/04_data_quality.sql src/pipeline.py
git commit -m "Load raw data, clean it in SQL and log every data-quality fix"
git remote add origin https://github.com/<your-username>/zippto-night-owl.git
git push -u origin main
```

## Day 2: margins and the 12 questions

```bash
git add sql/03_unit_economics.sql sql/05_questions.sql sql/06_policy.sql src/questions.py src/validate.py tests/test_pipeline.py data/clean outputs/questions outputs/answers_12.* outputs/dq_log.csv outputs/reconciliation.csv outputs/ue_* outputs/density_by_city.csv outputs/policy_* outputs/validation_pandas_vs_sql.csv
git commit -m "Unit economics, the 12 business questions, policy model and a pandas cross-check"
git push
```

## Day 3: the experiment and bonus analysis

```bash
git add src/experiment.py src/bonus.py outputs/experiment_* outputs/bonus_*
git commit -m "A/B readout with CUPED, bootstrap, novelty and habit checks; forecast and bonus analysis"
git push
```

## Day 4: dashboard and the AI layer

```bash
git add app .streamlit src/warehouse.py src/ai src/eval_ask.py tests/ask_eval.json outputs/ask_eval_results.csv
git commit -m "Streamlit dashboard, policy simulator and guarded Ask-the-data"
git push
```

Then deploy (below) so you have the dashboard link.

## Day 5: report, README and links

```bash
ZIPPTO_DASHBOARD_URL="https://<your-app>.streamlit.app" ZIPPTO_REPO_URL="https://github.com/<your-username>/zippto-night-owl" python src/report.py
# also replace <STREAMLIT_LINK> at the top of README.md
git add src/charts.py src/report.py report docs README.md scripts
git commit -m "Report, CFO memo, README and walkthrough notes"
git push
git status   # should say nothing to commit
```

## Deploying the dashboard (Streamlit Community Cloud)

1. Go to share.streamlit.io and sign in with GitHub.
2. Click **Create app** → **Deploy a public app from GitHub**, pick `zippto-night-owl`, branch `main`, main file `app/streamlit_app.py`.
3. Under **Advanced settings**, pick Python 3.12.
4. Optional: to switch on Claude for Ask the data, add a secret `ANTHROPIC_API_KEY = "..."`. Each question costs a small amount of API usage on your Anthropic account. Without it, the offline engine still answers.
5. Click **Deploy**, wait a couple of minutes, then open the link in an incognito window and try the filters.
