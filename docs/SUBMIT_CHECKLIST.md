# Submit in one sitting (Saturday 26 Dec)

Submissions close Sun 27 Dec, 11:59 PM IST. The AI walkthrough link comes 1 to 24 hours after you submit, and you get 48 hours to take it, so submitting on Saturday leaves room for it.

1. **Repo (2 min):** on github.com click **New repository**, name it `zippto-night-owl`, set it to **Public**, and add nothing (no README, .gitignore or licence).
2. **Access (1 min):** in the Claude GitHub App settings, add `zippto-night-owl` to the repositories Claude can use, then tell Claude it's done. Claude pushes the 5 commits and reads the repo back.
   - **If the app access doesn't work:** download `zippto-night-owl.bundle` from this task, then in a terminal in the folder where you saved it:
     ```bash
     git clone zippto-night-owl.bundle zippto-night-owl && cd zippto-night-owl && git remote set-url origin https://github.com/kathya30/zippto-night-owl.git && git push -u origin main
     ```
     Git asks you to sign in to GitHub once. This keeps all 5 commits and their history.
3. **Dashboard (5 min):** at share.streamlit.io, sign in with GitHub, click **Create app**, pick `zippto-night-owl`, branch `main`, main file `app/streamlit_app.py`, Python 3.12, then **Deploy**. Open the link in an incognito window and try a filter.
4. **Links (2 min):** send Claude the dashboard link. Claude puts it and the repo link into the README and report, rebuilds the report PDF and pushes it as a new commit.
5. **Report link (1 min):** use the GitHub link to `report/REPORT.pdf` (the CFO memo is page 1).
6. **Summary:** paste the 500-character text from `docs/SUBMISSION.md` into "What you built, in 3 lines".
7. **Yours alone:** tick the declaration and press **Submit**. Then keep a laptop, camera and mic ready for the walkthrough; `docs/WALKTHROUGH.md` is the talk track.

The portal's checklist asks for commits across the 5 days. The build commits are dated 21 Dec and the link update will be dated the day you submit, so the history will show those two days.
