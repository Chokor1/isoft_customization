# Copyright (c) 2026, Isoft and Contributors
# MIT License. See license.txt

"""Report print templates served from isoft_customization.

Frappe reads a query report's print template from `<report>.html` next to the
report's code, with no hook to replace it. This wraps the whitelisted
`frappe.desk.query_report.get_script` (the call that hands the template to the
browser) and swaps in our own copy for the reports listed in PRINT_FORMATS. The
script and everything else are core's, unchanged.

General Ledger: report_print/general_ledger.html shows the same design as
ERPNext's template, and also honours "Pick Columns" (see that file and
js/report_print_settings.js). Core printed the generic table whenever columns
were picked.
"""

from __future__ import unicode_literals

import frappe
from frappe.desk.query_report import get_script as core_get_script
from frappe.utils import get_html_format

#: Report name -> template file in isoft_customization/report_print/.
PRINT_FORMATS = {
	"General Ledger": "general_ledger.html",
}


@frappe.whitelist()
def get_script(report_name):
	out = core_get_script(report_name)
	template = PRINT_FORMATS.get(report_name)
	if template:
		path = frappe.get_app_path("isoft_customization", "report_print", template)
		html_format = get_html_format(path)
		if html_format:
			out["html_format"] = html_format
	return out
