"""Referral Engine backend package (project RE-001).

This package holds the backend for the "Personal referral link" story of the
Referral link and invites epic. The package initialiser itself defines no
functions; it only marks the directory as importable and documents the
layout. The modules are: config (environment settings), db (engine and
session handling), models (referral code and audit tables), referral_codes
(random code generation and the permanent per-user lookup), referral_links
(building the shareable link from a code), auth (signed session tokens that
identify the signed-in user), referral_screen (the HTML screen with the copy
action) and main (the FastAPI application factory and its routes).
"""
