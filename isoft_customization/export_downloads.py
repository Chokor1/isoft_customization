"""One-time downloads for generated exports.

Exports (spreadsheets, label sheets, PDFs) used to be saved as File records in
/files: every click left a copy on the site, readable by anyone holding the
link. Now the bytes sit in the Redis cache for a few minutes, keyed to the user
who made them, and the browser fetches them through `fetch`. Nothing is written
to disk or to tabFile.

`deliver` returns a URL, so callers keep returning `file_url` and the pages that
open it need no change.
"""

import frappe
from frappe import _

TTL_SECONDS = 15 * 60
_PREFIX = "isoft_customization_export:"


def deliver(filename, content):
	"""Hold `content` for the current user and return the URL that downloads it."""
	if isinstance(content, str):
		content = content.encode("utf-8")
	token = frappe.generate_hash(length=24)
	frappe.cache().set_value(
		_PREFIX + token,
		{"filename": filename, "content": content},
		user=frappe.session.user,
		expires_in_sec=TTL_SECONDS,
	)
	return "/api/method/isoft_customization.export_downloads.fetch?token=" + token


@frappe.whitelist()
def fetch(token):
	"""Send a held export back as a file download (same user, within 15 minutes)."""
	data = frappe.cache().get_value(_PREFIX + (token or ""), user=frappe.session.user, expires=True)
	if not data:
		frappe.throw(_("This download has expired. Please export again."))
	frappe.local.response.filename = data["filename"]
	frappe.local.response.filecontent = data["content"]
	frappe.local.response.type = "download"
