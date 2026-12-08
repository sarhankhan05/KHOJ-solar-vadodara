# Security & Privacy

## What this app handles

Electricity bills contain personal data: consumer number, name, address,
meter number and payment details. The survey workbook contains team emails
and site coordinates.

## How the app protects it

- Bill OCR and parsing run **locally**, in memory. No cloud OCR, no LLM call,
  no telemetry (Streamlit usage stats are disabled in `.streamlit/config.toml`).
- Uploaded bills are never written to disk by the app.
- Only extracted numeric fields are kept, for the length of the session.
- Test fixtures are synthetic or anonymised; real bills are not committed.

## If you find a security issue

Do not open a public issue with personal data in it. Contact the maintainers
privately (or open an issue that contains no data and asks for a private
channel), and give us time to fix it before disclosure.

## If you accidentally commit private data

1. Remove it from the working tree.
2. Tell the team immediately.
3. Rewrite history before pushing, or rotate the affected data if it was
   already pushed - deleting a file in a later commit does not remove it from
   git history.
