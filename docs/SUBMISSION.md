# Submission form

**Repository with your SQL or notebook:** your public GitHub repo URL (create it after 21 Dec, push the folder).

**Live dashboard link:** your Streamlit Community Cloud URL (main file `app/streamlit_app.py`). Check it opens in an incognito window.

**Report link:** the GitHub link to `report/REPORT.pdf`, or upload the PDF to Google Drive and set it to "Anyone with the link can view". The CFO memo is page 1.

**What you built, in 3 lines (under 600 characters):**

> A reproducible DuckDB SQL pipeline that cleans 340K messy orders (UTC/IST, duplicates, refunds), computes unit economics and a full A/B readout (CUPED, bootstrap, novelty, habit). Finding: nights lose ₹21.5/order from low store density, and free delivery's lift fades to 0 by week 8; keeping the ₹25 fee and cutting stores turns -₹6.3L into +₹2.8L per 8 weeks. Streamlit dashboard with a policy simulator and guarded Claude text-to-SQL (16/16 on tests). Next: pilot in Gurugram and test a ₹10-15 fee.

**Checklist from the portal:**
- [ ] Repo is public, with commits across the 5 days (see `docs/PUSH_PLAN.md`)
- [ ] Dashboard opens in an incognito window, filters work
- [ ] Report answers all 12 business questions (section 2 + appendix)
- [ ] CFO memo is in the report (page 1, also `report/CFO_MEMO.pdf`)
- [ ] Queries in the repo match the numbers in the report (the report is generated from the query outputs)
- [ ] Replace `<STREAMLIT_LINK>` and `<GITHUB_LINK>`: set them and rebuild the report:
  `ZIPPTO_DASHBOARD_URL=... ZIPPTO_REPO_URL=... python src/report.py`, and edit the two links at the top of README.md.
- [ ] The declaration checkbox and the Submit button are yours.
