# Responsible Credit AI: loan decision app

A student demonstration of a governed instant personal loan decision. A credit officer enters
an application, sees a recommendation with plain reasons, makes the final decision, and
downloads a customer letter. Business heads see lending outcomes and can explore a stricter or
looser approval limit.

**Not for real lending.** The assessment is learned from 1,000 German loans from the 1970s.

## Run it
Needs [uv](https://docs.astral.sh/uv/); it installs Python 3.13 and the exact package versions.

```
uv sync
uv run streamlit run loan_app/app.py --server.address localhost
```

On the New application screen, "Load demo applicant" fills in Priya. Keep `--server.address
localhost`: it stops others on your network from opening the app, which has no login.
Applications are stored in `loan_app/data/applications.db`, which is not committed. The app
cannot edit or delete records; for a clean demo, stop the app and remove that file.

## Host it online
The app runs on Streamlit Community Cloud, with records in a Neon Postgres database, because
files saved on the host may be lost.

1. Create a free project at neon.com (US region) and copy its connection string.
2. At share.streamlit.io, deploy `loan_app/app.py` from a repository you administer. Choose
   Python 3.13 under Advanced settings.
3. App settings > Sharing: choose "Only specific people can view this app" and invite people by
   email. **Do this before step 4**: an app from a public repository starts out public.
4. App settings > Secrets: add `database_url = "..."` (see `.streamlit/secrets.toml.example`).
   The side panel should now say "Shared online records". If it says "Records on this
   computer", records will be lost.

Everyone invited shares one list of applications, and officer names are not verified. Use made-up
applicants only. Export the Applications list regularly as a backup.

## What is where
| Path | Contents |
|---|---|
| `loan_app/` | The Streamlit app: screens, record keeping, customer letter |
| `credit_engine/` | Shared logic: code meanings, input checks, scoring, reason wording |
| `Model_Training/model.ipynb` | Trains the model and writes `d7_outputs/` |
| `build_d3.py` | Builds the dataset from `D3/raw/` |
| `tests/` | Automated checks: `uv run pytest` |

To rebuild everything: `uv run python build_d3.py`, run the notebook, then `uv run pytest`.

## Version 0.2: corrected data labels
Dataset D3-v0.1 and model pl-credit-v0.1 used the code table published with the Statlog data,
which is wrong for many fields. For example, EMI code 4 means the *lowest* share of income, not
the highest. D3-v0.2 uses the corrected table (Groemping 2019, UCI dataset 573).

- Do not use v0.1 labels, reasons or fairness results.
- Gender cannot be recovered from this data, so no gender fairness result can be drawn.
- The two Word guides in `Model_Training/` still describe v0.1.

## Known limits
- In this data, a higher EMI share goes with *lower* risk, against business sense. It affects the
  assessment but is never quoted to a customer as a reason.
- About 30% of the past loans went bad, far above a normal loan book, so approval rates look harsh.
- Officers type their name; there is no login or access control.
- Anyone with access to the database file could alter it outside the app.
