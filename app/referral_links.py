"""Shareable referral link construction (task-e7yufaACzKM, RE-001).

This file turns a referral code into the link a user shares. It has one
constant and one function. REFERRAL_PATH_PREFIX is the path segment that
marks a referral visit. build_referral_link() joins the configured public
base URL, that prefix and the code into a link such as
https://app.example.com/r/ABCD2345. It first checks that the code is exactly
8 characters from the unambiguous alphabet and raises ValueError otherwise,
so nothing but a well-formed code can ever be placed in a URL. The link
carries the random code only; it holds no user id, name or other personal
detail of the referrer.
"""

from app.referral_codes import CODE_ALPHABET, CODE_LENGTH

REFERRAL_PATH_PREFIX = "/r/"


def build_referral_link(base_url: str, code: str) -> str:
    if len(code) != CODE_LENGTH or not set(code) <= set(CODE_ALPHABET):
        raise ValueError("referral code is malformed")
    return f"{base_url.rstrip('/')}{REFERRAL_PATH_PREFIX}{code}"
