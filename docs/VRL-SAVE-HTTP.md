# Saving VRL metadata through Ariadne

The production HTTPS gateway previously lacked a PATCH handler. Saving metadata
or updating a reference therefore returned HTTP 501 with an HTML error page
before the request reached Ariadne's core or VRL. The browser attempted to
decode that page as JSON. The gateway now forwards PATCH through the same
origin checks and loopback bridge used for other VRL writes.

VRL API errors include their HTTP status and content type in the interface.
Edits are retained in the open form and in a per-image browser-tab session
draft. Reopening the image restores the draft, with a warning if the catalogue
has changed. A draft is never submitted automatically. A successful save or
explicit discard removes it. Browser session storage may be unavailable or
cleared when the tab closes, so keep the form open if a retry is needed.

For troubleshooting, use the request reference shown with the error. The
gateway and core record routing status and content type in
`%LOCALAPPDATA%\Ariadne\vrl-http.log`. VRL's service log records PATCH status
with the same reference. Request bodies, titles and query strings are excluded
from the gateway diagnostic log.

Run `python -m unittest discover -s tests -p test_vrl_ariadne_gateway.py` and
`node tests/test_vrl_http_errors.cjs` from the VRL checkout. The integration
test uses a temporary catalogue, the sibling Ariadne checkout and a temporary
TLS certificate. It covers saving, approval, master selection, rejection of
unsafe revocation, provenance and reopening the catalogue. It skips when the
sibling checkout or the Python cryptography package is unavailable.

The live check saved existing metadata unchanged and left reuse approval and
master selection untouched. Production approvals must be performed by the
operator.
