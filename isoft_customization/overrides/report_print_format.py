# Copyright (c) 2026, Isoft and Contributors
# MIT License. See license.txt

"""Pass-through left after the General Ledger print changes were reverted (70078cc).

Frappe keeps each site's hooks in Redis until the next clear-cache or migrate. A
site that pulled the revert without one still routes
frappe.desk.query_report.get_script here, and every query report failed with
"No module named ...". This only runs Frappe's own function. Once every site's
cache has been cleared it is never called and can be deleted.
"""

from __future__ import unicode_literals

import frappe
from frappe.desk import query_report


@frappe.whitelist()
def get_script(report_name):
	return query_report.get_script(report_name)
