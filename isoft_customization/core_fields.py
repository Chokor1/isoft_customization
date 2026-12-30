"""Fields that used to be edits inside frappe / erpnext and are Custom Fields now.

The database columns never went away, so a field created here shows the old data again.
A field core still has is skipped: this app may reach a server before the clean core
does, and the next migrate after that creates it.

Runs from after_migrate; idempotent.
"""
import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

FIELDS = {
	"Log Settings": [
		{
			"fieldname": "clear_scheduled_job_log_after",
			"fieldtype": "Int",
			"label": "Clear Scheduled Job Log After (Days)",
			"description": "Scheduled Job Logs older than this are deleted every day. Set 0 to keep them all.",
			"default": "90",
			"insert_after": "clear_activity_log_after",
		},
	],
	"Print Settings": [
		{
			"fieldname": "pdf_filename_prefix",
			"fieldtype": "Data",
			"label": "PDF File Name Prefix",
			"description": 'Added before the document name in the saved PDF / print file name (e.g. "ISOFT ERP - SINV-00001"). Leave blank for no prefix.',
			"default": "ISOFT ERP",
			"insert_after": "pdf_settings",
		},
	],
	"Quotation": [
		{
			"fieldname": "additional_item_details",
			"fieldtype": "Check",
			"label": "Additional Item Details",
			"default": "0",
			"depends_on": "eval:doc.docstatus",
			"insert_after": "items",
			"allow_on_submit": 1,
		},
		{
			"fieldname": "items_details",
			"fieldtype": "Table",
			"label": "Items Details",
			"options": "Quotation Additional Item Detail",
			"depends_on": "eval:doc.additional_item_details",
			"insert_after": "additional_item_details",
			"allow_on_submit": 1,
		},
	],
	"Sales Invoice Item": [
		{
			"fieldname": "prevdoc_docname",
			"fieldtype": "Link",
			"label": "Quotation",
			"options": "Quotation",
			"insert_after": "sales_invoice_item",
		},
	],
	"Sales Invoice": [
		{
			"fieldname": "additional_item_details",
			"fieldtype": "Check",
			"label": "Additional Item Details",
			"default": "0",
			"depends_on": "eval:doc.docstatus",
			"insert_after": "items",
			"allow_on_submit": 1,
		},
		{
			"fieldname": "items_details",
			"fieldtype": "Table",
			"label": "Items Details",
			"options": "Sales Invoice Additional Item Detail",
			"depends_on": "eval:doc.additional_item_details",
			"insert_after": "additional_item_details",
			"allow_on_submit": 1,
		},
		{
			"fieldname": "is_printed",
			"fieldtype": "Check",
			"label": "Is Printed",
			"default": "0",
			"insert_after": "group_same_items",
			"allow_on_submit": 1,
			"no_copy": 1,
			"read_only": 1,
		},
	],
	"Journal Entry": [
		{
			"fieldname": "is_invoice_outstanding_reconciliation",
			"fieldtype": "Check",
			"label": "Is Invoice Outstanding Reconciliation",
			"default": "0",
			"depends_on": "eval:doc.is_invoice_outstanding_reconciliation",
			"insert_after": "voucher_type",
			"read_only": 1,
		},
	],
	"GL Entry": [
		{
			"fieldname": "is_outstanding_reconciliation",
			"fieldtype": "Select",
			"label": "Is Outstanding Reconciliation",
			"options": "No\nYes",
			"default": "No",
			"insert_after": "is_cancelled",
		},
	],
	"Stock Settings": [
		{
			"fieldname": "sales_return_settings_section",
			"fieldtype": "Section Break",
			"label": "Sales Return Settings",
			"insert_after": "allow_from_pr",
		},
		{
			"fieldname": "force_warehouse_selection_on_returns",
			"fieldtype": "Check",
			"label": "Ask User to Select Warehouse on Sales Returns",
			"description": "The warehouse is not copied from the original document when a Credit Note (with Update Stock) or a Delivery Note Return is created. The user has to pick it.",
			"default": "0",
			"insert_after": "sales_return_settings_section",
		},
		{
			"fieldname": "allowed_return_warehouses",
			"fieldtype": "Table",
			"label": "Allowed Return Warehouses",
			"description": "Only these warehouses can be selected on Credit Notes and Delivery Note Returns. Leave empty to allow any warehouse.",
			"options": "Allowed Return Warehouse",
			"depends_on": "force_warehouse_selection_on_returns",
			"insert_after": "force_warehouse_selection_on_returns",
		},
	],
	"Stock Reconciliation": [
		{
			"fieldname": "auto_remove_items_with_no_change",
			"fieldtype": "Check",
			"label": "Auto Remove Items With No Change",
			"default": "0",
			"insert_after": "purpose",
		},
		{
			"fieldname": "update_valuation_and_qty_on_change_posting_date_and_time",
			"fieldtype": "Check",
			"label": "Update Valuation And Qty On Change Posting Date and Time",
			"default": "0",
			"depends_on": "eval:doc.set_posting_time",
			"insert_after": "set_posting_time",
		},
		{
			"fieldname": "default_warehouse",
			"fieldtype": "Link",
			"label": "Default Warehouse",
			"options": "Warehouse",
			"insert_after": "sb9",
		},
		{
			"fieldname": "section_break_zg4xc",
			"fieldtype": "Section Break",
			"insert_after": "default_warehouse",
		},
		{
			"fieldname": "scan_barcode",
			"fieldtype": "Data",
			"label": "Scan Barcode",
			"options": "Barcode",
			"insert_after": "section_break_zg4xc",
		},
	],
	"Item Price": [
		{
			"fieldname": "margin_type",
			"fieldtype": "Select",
			"label": "Margin Type",
			"options": "On Price List Rate\nOn Valuation Rate",
			"default": "On Price List Rate",
			"insert_after": "price_list_rate",
		},
		{
			"fieldname": "margin",
			"fieldtype": "Float",
			"label": "Margin (%)",
			"precision": "4",
			"depends_on": "eval:doc.selling;",
			"insert_after": "margin_type",
		},
		{
			"fieldname": "cost",
			"fieldtype": "Currency",
			"label": "Cost",
			"depends_on": "eval:doc.selling;",
			"read_only": 1,
			"insert_after": "margin",
		},
	],
	"Delivery Trip": [
		{
			"fieldname": "delivery_additions_section",
			"fieldtype": "Section Break",
			"label": "Delivery Additions",
			"insert_after": "optimize_route",
		},
		{
			"fieldname": "delivery_trip_additions",
			"fieldtype": "Table",
			"label": "Delivery Trip Additions",
			"options": "Delivery Trip Additions",
			"insert_after": "delivery_additions_section",
		},
	],
	"Item": [
		{
			"fieldname": "oem",
			"fieldtype": "Link",
			"label": "OEM",
			"options": "OEM",
			"insert_after": "item_group",
		},
	],
}

# (doctype, fieldname, property, value, property type)
PROPERTIES = [
	("Journal Entry", "finance_book", "read_only", 0, "Check"),
	(
		"Quotation", "status", "options",
		"Draft\nOpen\nReplied\nPartially Ordered\nOrdered\nPartially Invoiced\nInvoiced\nLost\nCancelled\nExpired",
		"Text",
	),
	("Journal Entry", "remark", "allow_on_submit", 1, "Check"),
	# Stops are not required: a trip may carry only extra items.
	("Delivery Trip", "delivery_stops", "reqd", 0, "Check"),
	# Purpose is a list the site can extend, each with its own account.
	("Stock Reconciliation", "purpose", "fieldtype", "Link", "Select"),
	("Stock Reconciliation", "purpose", "options", "Stock Reconciliation Type", "Text"),
	("Stock Reconciliation", "purpose", "default", "Stock Reconciliation", "Text"),
	("Stock Reconciliation Item", "current_qty", "in_list_view", 1, "Check"),
	("Stock Reconciliation Item", "current_qty", "in_preview", 1, "Check"),
	("Stock Reconciliation Item", "quantity_difference", "in_list_view", 1, "Check"),
	("Stock Reconciliation Item", "quantity_difference", "in_preview", 1, "Check"),
]


def setup():
	_add_reconciliation_types()

	fields = {}
	for doctype, rows in FIELDS.items():
		if not frappe.db.exists("DocType", doctype):
			continue
		meta = frappe.get_meta(doctype, cached=False)
		rows = [row for row in rows if not _is_core_field(meta, row["fieldname"])]
		if rows:
			fields[doctype] = [dict(row) for row in rows]

	if fields:
		create_custom_fields(fields, update=True)

	for doctype, fieldname, prop, value, prop_type in PROPERTIES:
		if frappe.db.exists("DocType", doctype) and frappe.get_meta(doctype).has_field(fieldname):
			make_property_setter(doctype, fieldname, prop, value, prop_type, validate_fields_for_doctype=False)

	_seed_print_prefix()


def _is_core_field(meta, fieldname):
	field = meta.get_field(fieldname)
	return bool(field and not field.get("is_custom_field"))


def _add_reconciliation_types():
	for purpose in ("Stock Reconciliation", "Opening Stock"):
		if frappe.db.exists("DocType", "Stock Reconciliation Type") and not frappe.db.exists(
			"Stock Reconciliation Type", purpose
		):
			frappe.get_doc({"doctype": "Stock Reconciliation Type", "purpose": purpose}).insert(ignore_permissions=True)


def _seed_print_prefix():
	"""A new site starts with the default; a prefix someone cleared stays cleared."""
	stored = frappe.db.sql(
		"select value from tabSingles where doctype='Print Settings' and field='pdf_filename_prefix'"
	)
	if not stored:
		frappe.db.set_value("Print Settings", "Print Settings", "pdf_filename_prefix", "ISOFT ERP", update_modified=False)
