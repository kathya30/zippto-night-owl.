#!/usr/bin/env bash
# Rebuilds everything from the raw CSVs: database, outputs, checks, charts and the report.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f data/raw/orders.csv ]; then
  echo "Downloading the Zippto v1.1 dataset"
  mkdir -p data/raw
  curl -sSL -o data/raw/dataset.zip "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
  python -c "import zipfile; zipfile.ZipFile('data/raw/dataset.zip').extractall('data/raw')"
  rm data/raw/dataset.zip
fi

cd src
python pipeline.py      # 01 staging, 02 clean, 03 unit economics, 04 data-quality log, 06 policy model
python questions.py     # 05: the 12 business questions
python validate.py      # independent pandas re-implementation must match the SQL
python experiment.py    # A/B readout
python bonus.py         # forecast, night users' day orders, promo, hours
python eval_ask.py      # accuracy of the Ask-the-data engine
python charts.py        # report figures
python report.py        # report/REPORT.pdf and report/CFO_MEMO.pdf
cd ..
python -m pytest -q tests
echo "Done. Start the dashboard with: streamlit run app/streamlit_app.py"
