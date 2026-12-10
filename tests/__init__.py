"""Test package for the Referral Engine backend (project RE-001).

This file defines no functions. It exists so the tests directory is a Python
package, which lets one test module import shared constants from another, for
example the test session secret and the test link base URL that conftest.py
declares. The package holds conftest.py with the shared fixtures (settings,
in-memory database, HTTP client and signed-in headers), test_referral_codes.py
with the tests for task-22zWGrim6ls "Generate referral code", and
test_referral_link.py with the tests for task-e7yufaACzKM "Build referral
link", including the headless browser check of the copy action. Run them all
with "python -m pytest" from the repository root.
"""
