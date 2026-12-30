"""Core's print page with a file name prefix (Print Settings > PDF File Name Prefix).

The browser and wkhtmltopdf name the saved file after the page title.
"""
import frappe
from frappe.www import printview as core

no_cache = 1
base_template_path = core.base_template_path


def get_context(context):
	result = core.get_context(context)
	title = (result or {}).get("title")
	if not title:
		return result

	prefix = frappe.db.get_single_value("Print Settings", "pdf_filename_prefix")
	if prefix and not title.startswith(prefix + " - "):
		result["title"] = "{0} - {1}".format(prefix, title)
	# Keeps the Website Settings title prefix off a print.
	result["title_prefix"] = ""
	return result
