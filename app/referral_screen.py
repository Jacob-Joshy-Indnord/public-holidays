"""Referral screen with the copy action (task-e7yufaACzKM, RE-001).

This file renders the small HTML screen on which a signed-in user sees their
referral link and copies it. It has one template and two functions.
render_referral_screen() returns the page for a given link and script nonce:
the link is HTML-escaped and shown in a read-only field next to a Copy button,
and a short script writes the field's value to the clipboard with
navigator.clipboard.writeText, falls back to selecting the text and using the
browser copy command, and reports success or failure in a live status line.
content_security_policy() returns the strict policy header that allows only
that one nonce-marked script and inline style block.
"""

from html import escape

_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Your referral link</title>
<style nonce="{nonce}">
body {{ font-family: system-ui, sans-serif; margin: 2rem; max-width: 40rem; }}
.row {{ display: flex; gap: 0.5rem; }}
#referral-link {{ flex: 1; padding: 0.5rem; font-size: 1rem; }}
#copy-referral-link {{ padding: 0.5rem 1rem; font-size: 1rem; }}
#copy-status {{ min-height: 1.5rem; }}
</style>
</head>
<body>
<h1>Your referral link</h1>
<p>Share this link. It is yours permanently.</p>
<div class="row">
<label for="referral-link" hidden>Referral link</label>
<input id="referral-link" type="text" readonly value="{link}">
<button id="copy-referral-link" type="button">Copy</button>
</div>
<p id="copy-status" role="status" aria-live="polite"></p>
<script nonce="{nonce}">
(function () {{
  var field = document.getElementById("referral-link");
  var button = document.getElementById("copy-referral-link");
  var status = document.getElementById("copy-status");
  function done() {{ status.textContent = "Link copied to clipboard."; }}
  function failed() {{
    field.focus();
    field.select();
    status.textContent = "Copy failed. The link is selected: press Ctrl+C or Cmd+C.";
  }}
  function legacyCopy() {{
    field.focus();
    field.select();
    try {{ return document.execCommand("copy"); }} catch (error) {{ return false; }}
  }}
  button.addEventListener("click", function () {{
    status.textContent = "";
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(field.value).then(done, function () {{
        if (legacyCopy()) {{ done(); }} else {{ failed(); }}
      }});
    }} else if (legacyCopy()) {{
      done();
    }} else {{
      failed();
    }}
  }});
}})();
</script>
</body>
</html>
"""


def render_referral_screen(link: str, nonce: str) -> str:
    return _PAGE.format(link=escape(link, quote=True), nonce=escape(nonce, quote=True))


def content_security_policy(nonce: str) -> str:
    return (
        "default-src 'none'; "
        f"script-src 'nonce-{nonce}'; "
        f"style-src 'nonce-{nonce}'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )
