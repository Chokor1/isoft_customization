"""Puts back the ERPNext pages and charts our copies had replaced.

A migrate never overwrites a newer record with an older file, so once ERPNext's own files
are restored, the changed Home and Accounting pages would still stay in the database.

Only records still exactly as we shipped them are touched; one a site changed since is
left alone. Runs from after_migrate and does nothing while ERPNext still has our files.
"""
import json
import os

import frappe

# (module, folder, file, doctype, name, "modified" of the version we shipped)
RESTORE = (
	("Selling", "dashboard_chart", "top_customers", "Dashboard Chart", "Top Customers", "2025-07-02 14:41:43"),
	("Buying", "dashboard_chart", "top_suppliers", "Dashboard Chart", "Top Suppliers", "2025-07-02 14:41:55"),
	("Stock", "dashboard_chart", "warehouse_wise_stock_value", "Dashboard Chart", "Warehouse wise Stock Value", "2025-07-02 14:50:46"),
	("Accounts", "dashboard_chart", "profit_and_loss", "Dashboard Chart", "Profit and Loss", "2025-07-02 14:51:47"),
	("Accounts", "accounts_dashboard", "accounts", "Dashboard", "Accounts", "2025-06-06 10:54:49"),
	("Setup", "workspace", "home", "Workspace", "Home", "2026-10-23 14:05:24"),
	("Accounts", "workspace", "accounting", "Workspace", "Accounting", "2026-10-23 14:04:39"),
)

REMOVED_CHARTS = (
	"Branches Sales Analysis",
	"Purchase Analysis by Brand and Item Group",
	"Sales Analysis by Brand and Item Group",
	"Sales vs Purchase",
	"Sales vs Purchase Analysis: Period vs Sales_total",
	"Sales vs Purchase Analysis: Period vs Sales_total-1",
)
REMOVED_DASHBOARDS = ("Business Overview", "Bussiness Overview")


def restore():
	for module, folder, file_name, doctype, name, ours in RESTORE:
		in_db = frappe.db.get_value(doctype, name, "modified")
		if not in_db or not str(in_db).startswith(ours):
			continue
		path = os.path.join(frappe.get_module_path(module), folder, file_name, file_name + ".json")
		if not os.path.exists(path):
			continue
		with open(path) as f:
			if json.load(f).get("modified", "").startswith(ours):
				continue  # ERPNext still carries our version
		from frappe.modules.import_file import import_file_by_path

		# `force` alone does not replace a newer record in v13.
		frappe.db.set_value(doctype, name, "modified", "2000-01-01", update_modified=False)
		import_file_by_path(path)

	accounts = frappe.get_module_path("Accounts")
	for name in REMOVED_DASHBOARDS:
		if not _shipped(accounts, "accounts_dashboard", name):
			_delete("Dashboard", name)
	for name in REMOVED_CHARTS:
		if _shipped(accounts, "dashboard_chart", name):
			continue
		# Personal copies of a page may still show the chart, which would leave an error box there.
		frappe.db.sql("delete from `tabWorkspace Chart` where chart_name = %s", name)
		frappe.db.sql("delete from `tabDashboard Chart Link` where chart = %s", name)
		_delete("Dashboard Chart", name)


def _shipped(module_path, folder, name):
	file_name = frappe.scrub(name)
	return os.path.exists(os.path.join(module_path, folder, file_name, file_name + ".json"))


def _delete(doctype, name):
	if frappe.db.get_value(doctype, name, "is_standard"):
		frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
