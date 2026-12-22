# Copyright (c) 2026, Isoft and Contributors
# MIT License. See license.txt

"""Pass-through left after the PDF image changes were reverted (70078cc).

Frappe keeps each site's hooks in Redis until the next clear-cache or migrate. A
site that pulled the revert without one still routes the PDF endpoints below
here, and every PDF download failed with "No module named ...". These only run
Frappe's own functions, unchanged. Once every site's cache has been cleared they
are never called and the file can be deleted.
"""

from __future__ import unicode_literals

import frappe
from frappe.utils import print_format


@frappe.whitelist(allow_guest=True)
def download_pdf(doctype, name, format=None, doc=None, no_letterhead=0):
	return print_format.download_pdf(doctype, name, format=format, doc=doc, no_letterhead=no_letterhead)


@frappe.whitelist()
def download_multi_pdf(doctype, name, format=None, no_letterhead=False, options=None):
	return print_format.download_multi_pdf(
		doctype, name, format=format, no_letterhead=no_letterhead, options=options
	)


@frappe.whitelist()
def report_to_pdf(html, orientation="Landscape"):
	return print_format.report_to_pdf(html, orientation=orientation)
