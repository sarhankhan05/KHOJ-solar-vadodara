# UI design notes

## Who it is for

A Vadodara homeowner who knows their monthly electricity bill but not what
"kWp", "performance ratio" or "degradation" mean. Every screen must answer one
of their questions: *How big should my system be? What will it cost? When
does it pay back? How long will it work?*

## Structure

- **Sidebar = the only input area.** Grouped as "Your home", with an optional
  bill scan at the top. Advanced assumptions are collapsed by default.
- **Top of the page = three answers**: recommended kWp, payback, 25-year net
  gain. The detail comes later.
- **Five tabs = five questions**, in the order a homeowner asks them:
  1. System size (and how long it will last)
  2. Money & payback
  3. Panel choice
  4. Load shifting
  5. Report
- **Progressive disclosure**: technical tables (factor scores, year-by-year,
  assumptions) live inside expanders, never on the default view.

## Plain-language rules

- Inputs say what they are in bill language: "units (kWh)", "sanctioned load",
  "shadow-free roof area", each with a `help=` tooltip.
- The offset is a percentage slider, not a fraction.
- Every result has a one-line "plain meaning" caption.
- Jargon is defined where it appears: kWp, PR, NPV, LCOE, IRR.
- Lifetime is explained as three separate things: 25-year warranty,
  25-30+ expected module life, 10-15-year inverter.
- The app never promises one number: ranges are shown and the warranty is
  labelled as a guarantee, not a prediction.

## Visual system

Adapted from the ui-ux-pro-max design system (minimal single-column pattern):

| Role | Colour |
|---|---|
| Primary | `#0891B2` |
| Secondary | `#22D3EE` |
| CTA / positive | `#22C55E` |
| Background | `#FFFFFF` |
| Surface | `#ECFEFF` |
| Text | `#164E63` |

Set in `.streamlit/config.toml`; a small CSS layer adds metric cards and
spacing. Glassmorphism was deliberately not used: it adds contrast and
legibility risks in a data-entry tool, and Streamlit's DOM makes it fragile.

## Accessibility / trust checks

- Text contrast on white ≥ 4.5:1 (dark teal on white).
- No colour-only meaning: warnings use text, not just red.
- Every form input has a visible label (Streamlit renders them).
- Errors are shown as text next to the bill fields.
- Nothing is applied silently: the bill values need an explicit checkbox
  confirmation before they reach the sizing engine.
- Estimates are labelled "estimates only, not financial advice".
