"""HTTP API for the Vadodara solar sizer.

A thin layer over the existing engines in ``core/``, ``billing/``, ``survey/``
and ``report/``. It contains no physics, tariff or finance formulas: it calls
the same engine functions, in the same order, as the Streamlit ``app.py`` and
returns the results as JSON for the React frontend.
"""
