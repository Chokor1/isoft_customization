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
			"fieldname": "transaction_time",
			"fieldtype": "Time",
			"label": "Time",
			"default": "Now",
			"insert_after": "transaction_date",
			"reqd": 1,
		},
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
		# See delivery_note_billing.py.
		{
			"fieldname": "delivery_note_per_billed_by",
			"fieldtype": "Select",
			"label": "Delivery Note Per Billed By",
			"description": "How the billed percentage of a Delivery Note is worked out: by invoiced amount (ERPNext's own way) or by invoiced quantity.",
			"options": "Amount\nQty",
			"default": "Amount",
			"insert_after": "clean_description_html",
		},
		# See overrides/stock_second_currency.py.
		{
			"fieldname": "stock_ledger_setting_section",
			"fieldtype": "Section Break",
			"label": "Stock Ledger Setting",
			"insert_after": "stock_auth_role",
		},
		{
			"fieldname": "enable_foreign_currency",
			"fieldtype": "Check",
			"label": "Enable Foreign Currency",
			"description": "Keeps the stock value in a second currency too, at the exchange rate of each purchase.",
			"default": "0",
			"insert_after": "stock_ledger_setting_section",
		},
		{
			"fieldname": "foreign_currency",
			"fieldtype": "Link",
			"label": "Foreign Currency",
			"options": "Currency",
			"depends_on": "eval:doc.enable_foreign_currency",
			"mandatory_depends_on": "eval:doc.enable_foreign_currency",
			"insert_after": "enable_foreign_currency",
		},
		{
			"fieldname": "backup_exchange_rate",
			"fieldtype": "Float",
			"label": "Backup Exchange Rate",
			"description": "Used when there is no Currency Exchange record.",
			"depends_on": "eval:doc.enable_foreign_currency",
			"mandatory_depends_on": "eval:doc.enable_foreign_currency",
			"insert_after": "foreign_currency",
		},
	],
	"Stock Ledger Entry": [
		{
			"fieldname": "foreign_stock_queue",
			"fieldtype": "Text",
			"label": "Foreign Stock Queue",
			"insert_after": "to_rename",
			"read_only": 1,
		},
		{
			"fieldname": "foreign_valuation_rate",
			"fieldtype": "Float",
			"label": "Foreign Valuation Rate",
			"insert_after": "foreign_stock_queue",
			"read_only": 1,
		},
	],
	"Delivery Note Item": [
		{
			"fieldname": "billed_qty",
			"fieldtype": "Float",
			"label": "Billed Qty",
			"insert_after": "billed_amt",
			"no_copy": 1,
			"read_only": 1,
		},
	],
	"Stock Entry": [
		{
			"fieldname": "transporter_info",
			"fieldtype": "Section Break",
			"label": "Transporter Info",
			"collapsible": 1,
			"depends_on": "eval:doc.stock_entry_type == \"Material Transfer\";",
			"insert_after": "total_additional_costs",
		},
		{
			"fieldname": "driver",
			"fieldtype": "Link",
			"label": "Driver",
			"options": "Driver",
			"insert_after": "transporter_info",
		},
		{
			"fieldname": "vehicle",
			"fieldtype": "Link",
			"label": "Vehicle",
			"options": "Vehicle",
			"insert_after": "driver",
		},
	],
	# See account_names.py.
	"Company": [
		{
			"fieldname": "add_abbr_to_account_name",
			"fieldtype": "Check",
			"label": "Add Abbr to Account Name",
			"default": "1",
			"bold": 1,
			"insert_after": "default_settings",
		},
	],
	# See party_accounts.py.
	"Accounts Settings": [
		{
			"fieldname": "party_account_setting_section",
			"fieldtype": "Section Break",
			"label": "Party Account Setting",
			"collapsible": 1,
			"insert_after": "use_custom_cash_flow",
		},
		{
			"fieldname": "enable_party_account_validation",
			"fieldtype": "Check",
			"label": "Enable Party Account Validation",
			"description": "Invoices only take an account listed on the customer or supplier, and an account already used cannot be taken off that list.",
			"default": "1",
			"insert_after": "party_account_setting_section",
		},
		{
			"fieldname": "unique_tax_id",
			"fieldtype": "Check",
			"label": "Unique Tax ID",
			"default": "1",
			"insert_after": "enable_party_account_validation",
		},
		{
			"fieldname": "skip_default_tax_id",
			"fieldtype": "Data",
			"label": "Skip Default Tax ID",
			"description": "A Tax ID many customers may share, for example 999999999.",
			"depends_on": "eval:doc.unique_tax_id",
			"insert_after": "unique_tax_id",
		},
	],
	"Bank Account": [
		{
			"fieldname": "show_in_print_format",
			"fieldtype": "Check",
			"label": "Show In Print Format",
			"default": "0",
			"depends_on": "eval:doc.is_company_account",
			"insert_after": "is_company_account",
		},
	],
	# See payment_rules.py.
	"Payment Entry": [
		{
			"fieldname": "is_advance",
			"fieldtype": "Check",
			"label": "Is Advance",
			"default": "0",
			"insert_after": "payment_order_status",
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

# Same shape. The site's own choice wins: where someone already set the property in Customize
# Form it is left alone, as it was while these were edits in the ERPNext files.
DEFAULTS = [
	# Customer receipts name an invoice, unless they are an advance.
	(
		"Payment Entry", "references", "mandatory_depends_on",
		'eval:!doc.is_advance && doc.payment_type === "Receive"', "Code",
	),
	("Bank Account", "iban", "mandatory_depends_on", "eval:doc.show_in_print_format", "Code"),
	# A copied invoice can be received again.
	("Purchase Invoice Item", "received_qty", "no_copy", 1, "Check"),
	# See overrides/stock_lifo.py.
	("Item", "valuation_method", "options", "\nFIFO\nLIFO\nMoving Average", "Text"),
	("Stock Settings", "valuation_method", "options", "FIFO\nLIFO\nMoving Average", "Text"),
]

# Properties that decide what the table looks like: column length and type, indexes. They
# are also set BEFORE the migrate, or it would first cut the column or drop the index.
COLUMNS = [
	# Subjects longer than the 140 characters of a Data field.
	("Notification", "subject", "fieldtype", "Small Text", "Select"),
	("Bank Account", "iban", "length", 31, "Int"),
	("Item", "disabled", "search_index", 1, "Check"),
	("Item", "is_fixed_asset", "search_index", 1, "Check"),
	("Item", "has_variants", "search_index", 1, "Check"),
	("Item", "is_sales_item", "search_index", 1, "Check"),
	("Item Price", "uom", "search_index", 1, "Check"),
	("Item Price", "price_list", "search_index", 1, "Check"),
	("Item Price", "selling", "search_index", 1, "Check"),
	("Item Tax", "tax_category", "search_index", 1, "Check"),
	("Item Tax", "valid_from", "search_index", 1, "Check"),
]


def before_migrate():
	_set_defaults(COLUMNS)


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

	_set_defaults(DEFAULTS)
	_set_defaults(COLUMNS)
	_create_missing_indexes()
	_seed_print_prefix()


def _set_defaults(rows):
	for doctype, fieldname, prop, value, prop_type in rows:
		if not frappe.db.exists("DocType", doctype) or not frappe.get_meta(doctype).has_field(fieldname):
			continue
		if frappe.db.exists(
			"Property Setter", {"doc_type": doctype, "field_name": fieldname, "property": prop}
		):
			continue
		make_property_setter(doctype, fieldname, prop, value, prop_type, validate_fields_for_doctype=False)


def _create_missing_indexes():
	"""A new site has no table change after this step, so the index would wait for one."""
	for doctype, fieldname, prop, _value, _type in COLUMNS:
		if prop != "search_index" or not frappe.db.table_exists(doctype):
			continue
		field = frappe.get_meta(doctype).get_field(fieldname)
		if field and field.search_index and not frappe.db.has_index("tab" + doctype, fieldname + "_index"):
			frappe.db.commit()  # an index change ends the transaction anyway
			frappe.db.add_index(doctype, [fieldname], fieldname + "_index")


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
