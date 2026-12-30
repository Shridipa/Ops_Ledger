# OpsLedger post-mortem

## Failure 1 — test import path

**Observed:** Initial GitHub Actions pytest collection failed with `ModuleNotFoundError: No module named 'app'`.

**Cause:** The app package marker was an empty file and the test runner import path was not explicitly set.

**Fix:** Added a package docstring in `app/__init__.py`, added `tests/conftest.py` to add the repository root to `sys.path`, and switched CI to `python -m pytest`.

## Failure 2 — pre-addendum fee test date

**Observed:** `test_pre_addendum_delivery_15_percent` expected a 15% fee but the rule engine returned ineligible because the fixture date was 91 days after delivery.

**Cause:** The test used the global 30 December 2026 date with a 30 September 2026 delivery, which is outside the 30-day refund window. The test intended to isolate the fee-version boundary, not the refund-window boundary.

**Fix:** Kept delivery date at 30 September 2026 and set the test's as-of date to 20 October 2026, so the order is 20 days old and the pre-addendum 15% fee is correctly exercised.

## Scope note

Offline evaluation validates deterministic business rules and fake-gateway recovery. It does not certify real provider quota, model answer quality, Render availability, or real payment settlement.
