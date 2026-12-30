"""Four official reports are ERPNext's own again; our versions have their own names.

Carries over what each site had set on the old name: the roles of the report, and the
saved reports users built on it (those use our columns, so they follow our version).
"""
import frappe

REPORTS = {
	"General Ledger": "ISOFT General Ledger",
	"Item-wise Sales Register": "ISOFT Item-wise Sales Register",
	"Sales Analytics": "ISOFT Sales Analytics",
	"Warehouse wise Item Balance Age and Value": "ISOFT Item Balance Age and Value",
}


def execute():
	for old, new in REPORTS.items():
		frappe.reload_doc("isoft_customization", "report", frappe.scrub(new))

		role = frappe.db.get_value("Custom Role", {"report": old}, "name")
		if role and not frappe.db.exists("Custom Role", {"report": new}):
			source = frappe.get_doc("Custom Role", role)
			copy = frappe.new_doc("Custom Role")
			copy.report = new
			copy.ref_doctype = source.ref_doctype
			for row in source.roles:
				copy.append("roles", {"role": row.role})
			copy.insert(ignore_permissions=True)

		frappe.db.sql("update `tabReport` set reference_report = %s where reference_report = %s", (new, old))
