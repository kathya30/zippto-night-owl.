all:
	bash scripts/run_all.sh
dashboard:
	streamlit run app/streamlit_app.py
test:
	python -m pytest -q tests
