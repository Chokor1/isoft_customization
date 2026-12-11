"""Delete the export files that earlier versions saved on every download.

Exports are now served once from the cache (see isoft_customization/export_downloads.py), so these copies
have no use. Only unattached files whose names match the exact generated
pattern (name + timestamp) are removed; anything a user uploaded or attached
to a document stays.
"""

import os
import re

import frappe

PATTERNS = [
	r"Tax-Summary-\d{4}-\d{2}-\d{2}-to-\d{4}-\d{2}-\d{2}[0-9a-f]{0,10}\.pdf",
]


def execute():
	rx = re.compile(r"^(?:%s)$" % "|".join(PATTERNS))
	rows = frappe.db.sql(
		"""select name, file_name, file_url from `tabFile`
		where is_folder = 0 and ifnull(attached_to_doctype, '') = ''""",
		as_dict=True,
	)
	for r in rows:
		if rx.match(r.file_name or "") or rx.match(os.path.basename(r.file_url or "")):
			# File.on_trash removes the copy on disk unless another File still points at it
			frappe.delete_doc("File", r.name, ignore_permissions=True, delete_permanently=True)

	# Copies written straight to disk with no File record
	still_used = {os.path.basename(u) for u in frappe.get_all("File", pluck="file_url") if u}
	for folder in (frappe.get_site_path("public", "files"), frappe.get_site_path("private", "files")):
		if not os.path.isdir(folder):
			continue
		for fn in os.listdir(folder):
			if rx.match(fn) and fn not in still_used:
				try:
					os.remove(os.path.join(folder, fn))
				except OSError:
					pass
