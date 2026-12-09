# Contributing

Thanks for helping with the Vadodara Solar Sizer. This is a student team
project, but the workflow is the same as any open-source repo.

## Set up the development environment

```bash
git clone <your-repo-url>
cd solar-vadodara
python -m venv .venv
```

Windows:

```bat
.venv\Scripts\activate
```

macOS / Linux:

```bash
source .venv/bin/activate
```

Then:

```bash
cd backend
pip install -r requirements-api.txt
python -m unittest discover -s tests -v
uvicorn api.main:app --reload --port 8000   # API
# in a second terminal:
cd frontend && npm install && npm run dev      # React app
```

Photo OCR is optional. Install Tesseract for your OS (see the README) and run
`python scripts/setup_tessdata.py` (from `backend/`) to set up the local language data.

## What you may and may not commit

Never commit:

- electricity bills (`Bills/`, images, PDFs of bills),
- the survey workbook (`*.xlsx`) or any personal data,
- `.venv/`, `tessdata/`, `__pycache__/`.

These are already in `.gitignore`. If you accidentally stage one, unstage it
and tell the team.

## Workflow

1. Pull the latest `main`.
2. Create a branch: `feature/bill-parser`, `fix/payback-rounding`, `docs/architecture`.
3. Make a small, focused change.
4. Add or update tests.
5. Run the whole suite from `backend/`: `python -m unittest discover -s tests -v`.
6. Update the docs if behaviour, a formula, a tariff or a data field changed.
7. Open a pull request using the template.

## Code rules

- `core/` must stay pure Python: no Streamlit, no pandas, no file I/O.
- Every public function gets a docstring. If it implements a formula,
  reference the formula ID (`F1`-`F29`) and the source.
- Every new formula must be added to `docs/FORMULAS.md` and covered by a test.
- Tariffs, subsidies and policy rates live in one dated place
  (`core/tariff.py`, `core/finance.py`) with a source comment - never inline
  rupee constants in functions.
- Use plain, descriptive names and SI units in identifiers (`kwp`, `kwh`,
  `m2`).
- Prefer a `ValueError` for bad input and a typed dataclass for results.

## Commit messages

Short imperative subject, optional body:

```
Add MGVCL e-bill layout to the parser

The portal bill prints "Total Consumption" instead of the KWH
difference row. Cover it with a fixture and a parser test.
```

## Review

- At least one teammate reviews a pull request.
- A PR is mergeable when the tests pass and the reviewer approves.
- Squash-merge is preferred to keep `main` readable.
