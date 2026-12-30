from __future__ import unicode_literals

app_name = "isoft_customization"
app_title = "ISOFT Customization"
app_publisher = "Isoft"
app_description = "ISOFT customizations for Frappe / ERPNext"
app_icon = "octicon octicon-file-spreadsheet"
app_color = "green"
app_email = "abbasschokor225@gmail.com"
app_license = "MIT"

# adds the "Excel" button to every child table grid in the desk
app_include_js = [
	# Search box on long form child tables (find, edit or delete rows across pages). See grid_search.js.
	"/assets/isoft_customization/js/grid_search.js",
	"/assets/isoft_customization/js/grid_excel.js",
	# Adds the "Include Barcode" filter to five ERPNext stock reports. Must load
	# before any report script, which app_include_js does.
	"/assets/isoft_customization/js/report_barcode_filter.js",
	# Only the allowed warehouses on sales returns. See return_warehouses.py.
	"/assets/isoft_customization/js/return_warehouses.js",
	# Full-width Desk by default: seeds localStorage.container_fullwidth when it
	# is absent, which is what flipping the two literals in toolbar.js did.
	"/assets/isoft_customization/js/fullwidth_default.js",
	# Company-wise naming series: rebuilds the naming_series dropdown from the
	# Isoft Naming Series Settings map shipped in boot. Inert while disabled.
	"/assets/isoft_customization/js/company_naming_series.js",
	# Naming Series Per User: only the user's own series in the dropdown.
	"/assets/isoft_customization/js/naming_series_per_user.js",
	# Customer before items on a Quotation.
	"/assets/isoft_customization/js/party_before_item.js",
	# Louder navbar bell: gold pulsing halo, ring shake and an unread-count badge
	# layered over core's tiny red dot. Pairs with css/notification_attention.css.
	"/assets/isoft_customization/js/notification_attention.js",
	# Reason prompts before cancelling selling documents and submitting credit
	# notes, per the Document Reasons checkboxes on Selling Settings.
	"/assets/isoft_customization/js/document_reasons.js",
	# Keeps Delivery Note / Purchase Receipt prices on the invoices made from them, per
	# Selling / Buying Settings. See linked_document_prices.py.
	"/assets/isoft_customization/js/linked_document_prices.js",
	# Target Total Assistant: fits the free item lines of a draft Quotation /
	# Delivery Note / Sales Invoice to a typed Grand Total or Net Total. The
	# math file is Frappe-free so Node can unit-test it; it must load first.
	"/assets/isoft_customization/js/target_total_math.js",
	"/assets/isoft_customization/js/target_total_assistant.js",
	# Sales discount limits: locks the discount fields of lines whose limit is
	# 0% for the current user. See discount_limits.py / discount_limits.js.
	"/assets/isoft_customization/js/discount_limits.js",
	# Scan Barcode on selling documents applies the barcode's UOM. See barcode_uom.py.
	"/assets/isoft_customization/js/barcode_uom_scan.js",
	# An item load never leaves rate 0 on a priced selling line (random 100% discount). See the file.
	"/assets/isoft_customization/js/item_details_rate.js",
	# Recorder for lines that reach 100% discount by themselves (diagnostics only). See discount_trace.py.
	"/assets/isoft_customization/js/discount_trace.js",
	# Save right after typing in a Code / Text Editor field (print formats, scripts) kept
	# the old text: core copies editor content 300 ms late. Flushes it before save.
	"/assets/isoft_customization/js/editor_save_flush.js",
	# Selling Settings "Several Sales Invoices from One Quotation" = Ask: confirmation
	# listing the existing invoices. See quotation_invoices.py.
	"/assets/isoft_customization/js/quotation_invoices.js",
	# Total Lines / Total Quantity beside the Scan Barcode box. See scan_totals.py.
	"/assets/isoft_customization/js/scan_totals.js",
	# Large Purchase Invoices / Receipts: hides Submit and Cancel while the background job runs. See background_submit.py.
	"/assets/isoft_customization/js/background_submit_form.js",
	# Report Print / PDF: a column list picked once no longer forces the generic table
	# (dropping General Ledger's own layout) on every later print until refresh. See the file.
	"/assets/isoft_customization/js/report_print_settings.js",
	# First save of a Print Format after opening it stored the original HTML: a meta load
	# swapped the open document for a copy. Open forms keep their document. See the file.
	"/assets/isoft_customization/js/open_form_doc_guard.js",
	# Helper: change a window ERPNext builds in its own code. Used by move_stock.js and item.js.
	"/assets/isoft_customization/js/dialog_fields.js",
	# Unit in the Move Stock window. See move_stock.py.
	"/assets/isoft_customization/js/move_stock.js",
	# Payment term with a discount date but no discount.
	"/assets/isoft_customization/js/payment_schedule_discount.js",
]

# Scan Barcode lookup also returns the barcode's UOM (Item Barcode.posa_uom); every
# other answer is ERPNext's own. See barcode_uom.py.
override_whitelisted_methods = {
	"erpnext.selling.page.point_of_sale.point_of_sale.search_for_serial_or_batch_or_barcode_number":
		"isoft_customization.barcode_uom.search_for_serial_or_batch_or_barcode_number",
	# Split into an existing batch. See batch_split.py.
	"erpnext.stock.doctype.batch.batch.split_batch": "isoft_customization.batch_split.split_batch",
	# Difference Account from the Stock Reconciliation Type.
	"erpnext.stock.doctype.stock_reconciliation.stock_reconciliation.get_difference_account":
		"isoft_customization.overrides.stock_reconciliation.get_difference_account",
	# Old address of a function that lived in core. See print_marks.py.
	"erpnext.accounts.doctype.sales_invoice.sales_invoice.mark_as_printed":
		"isoft_customization.print_marks.mark_as_printed",
	# Invoice made from a quotation keeps the link to it. See quotation_invoices.py.
	"erpnext.selling.doctype.quotation.quotation.make_sales_invoice":
		"isoft_customization.quotation_invoices.make_sales_invoice",
	# Unit in the Move Stock window. See move_stock.py.
	"erpnext.stock.doctype.stock_entry.stock_entry_utils.make_stock_entry":
		"isoft_customization.move_stock.make_stock_entry",
}

app_include_css = [
	"/assets/isoft_customization/css/grid_search.css",
	"/assets/isoft_customization/css/notification_attention.css",
	"/assets/isoft_customization/css/target_total_assistant.css",
	"/assets/isoft_customization/css/scan_totals.css",
]

# ISOFT favicon instead of Frappe's / ERPNext's when Website Settings has none.
# A function rather than `website_context`: that hook is last-app-wins, and
# erpnext sorts after this app in sites/apps.txt.
update_website_context = ["isoft_customization.branding.update_website_context"]

# DataTables on every website page: web pages such as stock-tool are built on it.
web_include_js = [
	"/assets/isoft_customization/lib/jquery.dataTables.min.js",
	"/assets/isoft_customization/lib/dataTables.bootstrap5.min.js",
]
web_include_css = ["/assets/isoft_customization/lib/dataTables.bootstrap5.min.css"]

# Called by name inside the Sales Invoice print formats. See print_marks.py.
jenv = {
	"methods": [
		"getsumreturned:isoft_customization.print_marks.getsumreturned",
		"mark_as_printed:isoft_customization.print_marks.mark_as_printed",
	]
}

scheduler_events = {
	# Log Settings "Clear Scheduled Job Log After". See job_log_cleanup.py.
	"daily_long": ["isoft_customization.job_log_cleanup.clear"],
	"cron": {
		"30 * * * *": ["isoft_customization.item_price_margin.update_all"],
	},
}

# bulk "Stop" action in the Material Request list view
doctype_list_js = {
	"Material Request": "public/js/material_request_list.js",
	"Quotation": "public/js/quotation_list.js",
}
# Sales Invoices made from the quotation, among its connections.
override_doctype_dashboards = {"Quotation": "isoft_customization.overrides.quotation.get_dashboard_data"}


# Payment notifications, moved here from ERPNext core. The DocType and both triggers
# were sitting in erpnext/accounts; nothing about them is ERPNext. Frappe merges
# doc_events across apps, so these stack with ERPNext's own on_submit handlers
# rather than replacing them.
doc_events = {
	# Company-wise naming series. before_naming runs inside set_new_name, before
	# the series counter is consumed, so a disallowed series is rejected without
	# burning a number. No-op unless Isoft Naming Series Settings is enabled.
	"*": {
		"before_naming": "isoft_customization.isoft_customization.doctype.isoft_naming_series_settings.isoft_naming_series_settings.apply_company_naming_series",
		"validate": "isoft_customization.isoft_customization.doctype.naming_series_per_user.naming_series_per_user.validate_naming_series_for_user",
	},
	# First password of a new user: random and shown once, never a fixed one. See new_user.py.
	"User": {
		"after_insert": "isoft_customization.new_user.after_insert",
	},
	"Sales Invoice": {
		"before_insert": "isoft_customization.print_marks.reset_on_insert",
		# Keep Delivery Note prices, per Selling Settings. See linked_document_prices.py.
		# Tax Id from the Customer when a document made from a Quotation arrives
		# without one (the quotation's tax_id is no_copy). See party_tax_id.py.
		"set_missing_values": [
			"isoft_customization.linked_document_prices.on_map",
			"isoft_customization.party_tax_id.fill_from_customer",
			"isoft_customization.item_default_rules.apply_on_transaction",
		],
		"before_validate": "isoft_customization.linked_document_prices.keep_prices",
		"validate": [
			"isoft_customization.linked_document_prices.release",
			"isoft_customization.party_tax_id.fill_from_customer",
			# Per-user maximum line discounts. See discount_limits.py.
			"isoft_customization.discount_limits.validate_discounts",
			# Income account by item condition. See item_default_rules.py.
			"isoft_customization.item_default_rules.apply_on_transaction",
			# Reserve Stock: forced off where it cannot apply, warehouse required, bundle
			# components kept. See invoice_reservation.py.
			"isoft_customization.invoice_reservation.validate_sales_invoice",
			# One invoice per Quotation (Prevent mode), per Selling Settings. See quotation_invoices.py.
			"isoft_customization.quotation_invoices.validate",
		],
		"on_submit": "isoft_customization.isoft_customization.doctype.invoice_payment_notification.invoice_payment_notification.trigger_notification_on_sales_invoice_submit",
		# Mandatory reasons, per Selling Settings. See document_reasons.py.
		# Batch ownership check runs first so a bad batch fails before docstatus is
		# written (and before anyone is asked for a reason). See batch_integrity.py.
		"before_submit": [
			"isoft_customization.batch_integrity.validate_batch_belongs_to_item",
			"isoft_customization.document_reasons.validate_credit_note_reason",
		],
		# saft_xml auto-submits non-POS invoices AND every return from before_save,
		# which skips before_submit; these re-run right before that write.
		"before_save": [
			"isoft_customization.batch_integrity.validate_batch_on_auto_submit",
			"isoft_customization.document_reasons.validate_credit_note_reason",
		],
		"before_cancel": "isoft_customization.document_reasons.validate_cancel_reason",
	},
	# The Keep Delivery Note / Purchase Receipt Prices switches reach the desk through bootinfo.
	"Selling Settings": {
		"on_update": "isoft_customization.linked_document_prices.clear_boot_cache",
	},
	"Buying Settings": {
		"on_update": "isoft_customization.linked_document_prices.clear_boot_cache",
	},
	"Quotation": {
		"validate": "isoft_customization.discount_limits.validate_discounts",
		"before_cancel": "isoft_customization.document_reasons.validate_cancel_reason",
	},
	"Sales Order": {
		"before_cancel": "isoft_customization.document_reasons.validate_cancel_reason",
		# Tax Id from the Customer, same reason as Sales Invoice. See party_tax_id.py.
		"set_missing_values": "isoft_customization.party_tax_id.fill_from_customer",
		"validate": [
			"isoft_customization.party_tax_id.fill_from_customer",
			"isoft_customization.discount_limits.validate_discounts",
		],
	},
	"Delivery Note": {
		"validate": "isoft_customization.discount_limits.validate_discounts",
		"before_submit": "isoft_customization.batch_integrity.validate_batch_belongs_to_item",
		"before_cancel": "isoft_customization.document_reasons.validate_cancel_reason",
	},
	"Payment Entry": {
		"on_submit": "isoft_customization.isoft_customization.doctype.invoice_payment_notification.invoice_payment_notification.trigger_notification_on_payment_submit",
	},
	# Default accounts by condition (e.g. non-stock items -> services income). See item_default_rules.py.
	"Item": {
		"validate": "isoft_customization.item_default_rules.apply_to_item",
	},
	"Stock Entry Type": {
		"validate": "isoft_customization.stock_entry_type_accounts.validate_type_accounts",
	},
	# Item Group parents may not loop (hung every sales document in the loop). See item_group_guard.py.
	"Item Group": {
		"validate": "isoft_customization.item_group_guard.validate_parent",
	},
	# Batch <-> Item integrity. See batch_integrity.py.
	# Guard 1: Batch.item cannot be re-pointed once the ledger has stock under it.
	"Batch": {
		"validate": "isoft_customization.batch_integrity.prevent_item_reassignment",
	},
	# Guard 2: every batch-bearing row must be owned by its item, checked before
	# docstatus is written. Sales Invoice and Delivery Note are wired above.
	"Purchase Receipt": {
		"before_submit": "isoft_customization.batch_integrity.validate_batch_belongs_to_item",
	},
	"Purchase Invoice": {
		# One supplier invoice number per supplier. See supplier_invoice_duplicates.py.
		"before_submit": [
			"isoft_customization.batch_integrity.validate_batch_belongs_to_item",
			"isoft_customization.supplier_invoice_duplicates.check",
		],
		# Keep Purchase Receipt prices, per Buying Settings. See linked_document_prices.py.
		"set_missing_values": "isoft_customization.linked_document_prices.on_map",
		"before_validate": "isoft_customization.linked_document_prices.keep_prices",
		"validate": [
			"isoft_customization.linked_document_prices.release",
			"isoft_customization.supplier_invoice_duplicates.validate",
			# Order Stock. See invoice_reservation.py.
			"isoft_customization.invoice_reservation.validate_purchase_invoice",
		],
	},
	"Stock Entry": {
		# Difference Account from the Stock Entry Type, before ERPNext refuses an empty one.
		"before_validate": "isoft_customization.stock_entry_type_accounts.apply_to_stock_entry",
		"before_submit": "isoft_customization.batch_integrity.validate_batch_belongs_to_item",
	},
	"Stock Reconciliation": {
		"before_submit": "isoft_customization.batch_integrity.validate_batch_belongs_to_item",
	},
	# Refuse a Pricing Rule that collides with another active rule of the same
	# priority (ERPNext would fail every line both match). The form offers the
	# fixes before it gets here. See pricing_rule_conflicts.py.
	"Pricing Rule": {
		"validate": "isoft_customization.pricing_rule_conflicts.validate_no_conflicts",
	},
}

# Checks added to whatever each document already runs above.
# Frozen posting date and "belongs to this company", on save. See company_checks.py.
for _doctype, _event, _handler in (
	("Sales Invoice", "before_validate", "isoft_customization.company_checks.check_pos_profile"),
	("Journal Entry", "validate", "isoft_customization.company_checks.check_frozen_date"),
	("Payment Entry", "validate", "isoft_customization.company_checks.check_frozen_date"),
	("Purchase Invoice", "validate", "isoft_customization.company_checks.check_frozen_date"),
	("Sales Invoice", "validate", "isoft_customization.company_checks.check_frozen_date"),
	("Purchase Invoice", "validate", "isoft_customization.company_checks.check_company"),
	("Sales Invoice", "validate", "isoft_customization.company_checks.check_company"),
	("Delivery Note", "validate", "isoft_customization.company_checks.check_company"),
	# Warehouse on sales returns. See return_warehouses.py.
	("Delivery Note", "validate", "isoft_customization.return_warehouses.validate_return"),
	("Sales Invoice", "validate", "isoft_customization.return_warehouses.validate_return"),
	("Stock Settings", "validate", "isoft_customization.return_warehouses.validate_settings"),
	("Stock Settings", "on_update", "isoft_customization.return_warehouses.clear_boot_cache"),
	# Ledger lines of a clearing journal. See outstanding_reconciliation_mark.py.
	("GL Entry", "before_insert", "isoft_customization.outstanding_reconciliation_mark.mark_gl_entry"),
	# Own account and one NIF per customer / supplier. See party_accounts.py.
	("Customer", "before_validate", "isoft_customization.party_accounts.strip_tax_id"),
	("Supplier", "before_validate", "isoft_customization.party_accounts.strip_tax_id"),
	("Customer", "validate", "isoft_customization.party_accounts.validate_party"),
	("Supplier", "validate", "isoft_customization.party_accounts.validate_party"),
	("Sales Invoice", "validate", "isoft_customization.party_accounts.validate_sales_invoice"),
	("Purchase Invoice", "validate", "isoft_customization.party_accounts.validate_purchase_invoice"),
	# Supplier of a landed cost booked on that supplier's own account.
	("GL Entry", "before_validate", "isoft_customization.party_accounts.fill_supplier"),
	# Every attribute on a new variant. See item_variants.py.
	("Item", "validate", "isoft_customization.item_variants.validate_item"),
	# Second currency of the stock value. See overrides/stock_second_currency.py.
	("Stock Settings", "validate", "isoft_customization.overrides.stock_second_currency.validate_settings"),
):
	_events = doc_events.setdefault(_doctype, {})
	_handlers = _events.get(_event) or []
	_events[_event] = ([_handlers] if isinstance(_handlers, str) else _handlers) + [_handler]

# Total Lines / Total Quantity beside the Scan Barcode box, added to whatever each
# document already runs above. Second event: Update Items on submitted orders.
# Same list as DOCTYPES in scan_totals.py.
for _doctype in (
	"Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice", "Sales POS Invoice",
	"Request for Quotation", "Supplier Quotation", "Purchase Order", "Purchase Receipt", "Purchase Invoice",
	"Material Request", "Stock Entry", "Stock Reconciliation",
):
	_events = doc_events.setdefault(_doctype, {})
	for _event in ("validate", "before_update_after_submit"):
		_handlers = _events.get(_event) or []
		_events[_event] = ([_handlers] if isinstance(_handlers, str) else _handlers) + [
			"isoft_customization.scan_totals.set_totals"
		]


# Create > Quotation on Sales Order, moved out of ERPNext's own sales_order.js, and
# Get Items From > Quotation on the Quotation form.
# Frappe merges doctype_js across apps, so these stack with ERPNext's rather than
# replacing them.
doctype_js = {
	"Sales Order": "public/js/sales_order.js",
	"Quotation": "public/js/quotation.js",
	# Target Total Assistant button (Quotation gets it inside quotation.js).
	"Sales Invoice": "public/js/sales_invoice.js",
	"Delivery Note": "public/js/delivery_note.js",
	# Default Difference Account per Stock Entry Type. See stock_entry_type_accounts.py.
	"Stock Entry": "public/js/stock_entry.js",
	"Stock Entry Type": "public/js/stock_entry_type.js",
	"Pricing Rule": "public/js/pricing_rule.js",
	"Journal Entry": "public/js/journal_entry.js",
	"Landed Cost Voucher": "public/js/landed_cost_accounts.js",
	# Fetch Items from Warehouse with Brand and Item Group filters. See stock_reco_fetch.py.
	"Stock Reconciliation": ["public/js/stock_reconciliation.js", "public/js/stock_reconciliation_defaults.js"],
	# Cost and margin. See item_price_margin.py.
	"Item Price": "public/js/item_price.js",
	# Create Variant window. See item_variants.py.
	"Item": "public/js/item.js",
}

# Large documents submit / cancel from the long queue instead of inside the HTTP
# request, which the web tier kills after 120 s. See background_submit.py.
# Threshold: site_config `background_submit_min_rows` (default 200, 0 = off).
override_doctype_class = {
	"Purchase Invoice": "isoft_customization.overrides.purchase_invoice.IsoftPurchaseInvoice",
	# Same for Purchase Receipt, stacked on isoft_angola_tax_compliance's class. See overrides/purchase_receipt.py.
	"Purchase Receipt": "isoft_customization.overrides.purchase_receipt.IsoftPurchaseReceipt",
	# Apply On "Item Group and Brand": keeps both tables on save. See item_group_and_brand.py.
	"Pricing Rule": "isoft_customization.overrides.pricing_rule.IsoftPricingRule",
	# CC field on Auto Email Report. See auto_email_report_cc.py.
	"Auto Email Report": "isoft_customization.overrides.auto_email_report.IsoftAutoEmailReport",
	# Cost-only change of serialized stock, even back-dated. See serial_cost_reconciliation.py.
	"Stock Reconciliation": "isoft_customization.overrides.stock_reconciliation.IsoftStockReconciliation",
	# Statuses Partially Invoiced and Invoiced. See overrides/quotation.py.
	"Quotation": "isoft_customization.overrides.quotation.IsoftQuotation",
	# Item and serial checks after the batches are made. See overrides/stock_entry.py.
	"Stock Entry": "isoft_customization.overrides.stock_entry.IsoftStockEntry",
	# Prefix that is a complete series. See overrides/document_naming_rule.py.
	"Document Naming Rule": "isoft_customization.overrides.document_naming_rule.IsoftDocumentNamingRule",
}

# Changes to ERPNext / Frappe functions v13 has no hook for, one topic per file. They go
# through patching.wrap, so running them on every request and job costs nothing.
_RUNTIME_PATCHES = [
	"isoft_customization.account_names.apply",
	"isoft_customization.account_currency.apply",
	"isoft_customization.invoice_outstanding.apply",
	"isoft_customization.payment_rules.apply",
	"isoft_customization.pricing_rule_filters.apply",
	"isoft_customization.item_variants.apply",
	"isoft_customization.delivery_note_billing.apply",
	"isoft_customization.overrides.stock_lifo.apply",
	"isoft_customization.overrides.stock_second_currency.apply",
	"isoft_customization.data_import_rules.apply",
	"isoft_customization.backup_access.apply",
]

# Stock Analytics opening-balance backport (erpnext 008f2a6b6). v13 cannot override a
# report's functions, so they are reassigned at runtime: before_request covers report
# runs from the desk, before_job covers prepared reports in the background workers.
# Idempotent and a no-op once ERPNext has the fix. See overrides/stock_analytics.py.
# Pricing Rule "Item Group and Brand" matching is reassigned the same way, for the
# same reason: v13 has no hook into how rules are looked up. See item_group_and_brand.py.
before_request = [
	"isoft_customization.overrides.stock_analytics.apply",
	# Stock Settings "Leave automatic Material Requests as Draft". See reorder_draft.py.
	"isoft_customization.reorder_draft.apply",
	"isoft_customization.item_group_and_brand.apply",
	"isoft_customization.invoice_reservation.apply",
	# Stock repost backport: later transfers into an already-reposted warehouse. See overrides/stock_repost.py.
	"isoft_customization.overrides.stock_repost.apply",
	"isoft_customization.return_warehouses.apply",
	# Prices, serials and quantities on returns. See sales_return_rules.py.
	"isoft_customization.sales_return_rules.apply",
	"isoft_customization.credit_limit.apply",
] + _RUNTIME_PATCHES
before_job = [
	"isoft_customization.overrides.stock_analytics.apply",
	"isoft_customization.reorder_draft.apply",
	"isoft_customization.item_group_and_brand.apply",
	"isoft_customization.invoice_reservation.apply",
	"isoft_customization.overrides.stock_repost.apply",
	"isoft_customization.return_warehouses.apply",
	# Prices, serials and quantities on returns. See sales_return_rules.py.
	"isoft_customization.sales_return_rules.apply",
	"isoft_customization.credit_limit.apply",
] + _RUNTIME_PATCHES


# Ships the company-wise naming series map to the desk (see company_naming_series.js).
# Also the Keep Delivery Note / Purchase Receipt Prices switches (see linked_document_prices.js).
boot_session = [
	"isoft_customization.isoft_customization.doctype.isoft_naming_series_settings.isoft_naming_series_settings.boot_session",
	"isoft_customization.linked_document_prices.boot_session",
	# Selling Settings "Several Sales Invoices from One Quotation". See quotation_invoices.py.
	"isoft_customization.quotation_invoices.boot_session",
	# ISOFT logo where ERPNext's would show. See branding.py.
	"isoft_customization.branding.boot_session",
	"isoft_customization.return_warehouses.boot_session",
	"isoft_customization.isoft_customization.doctype.naming_series_per_user.naming_series_per_user.boot_session",
]


# Seed the Portuguese overrides as Translation records. The CSV in translations/ is
# the source of truth; this only guarantees it beats erpnext's catalogue, which
# sorts after this app in sites/apps.txt. See translations_override.py.
# Column types and indexes, before the migrate compares the tables. See core_fields.py.
before_migrate = ["isoft_customization.core_fields.before_migrate"]

after_migrate = [
	# Fields that were edits inside frappe / erpnext. First: later steps place fields after them.
	"isoft_customization.core_fields.setup",
	# ERPNext's own Home, Accounting and charts back in place of our copies.
	"isoft_customization.core_records.restore",
	"isoft_customization.core_records.disable_notifications",
	"isoft_customization.core_records.keep_isoft_print_style",
	"isoft_customization.core_records.remove_porters",
	"isoft_customization.translations_override.sync_translations",
	# Selling Settings "Document Reasons" switches and the reason fields they fill.
	"isoft_customization.document_reasons.setup_custom_fields",
	# Default Difference Account table on Stock Entry Type.
	"isoft_customization.stock_entry_type_accounts.setup_custom_fields",
	# Selling / Buying Settings switches that keep Delivery Note / Purchase Receipt
	# prices on invoices. After the line above: the selling section sits below the
	# Document Reasons checkboxes.
	"isoft_customization.linked_document_prices.setup_custom_fields",
	# Selling Settings "Several Sales Invoices from One Quotation", below the section above.
	"isoft_customization.quotation_invoices.setup_custom_fields",
	# Total Lines / Total Quantity beside the Scan Barcode box. See scan_totals.py.
	"isoft_customization.scan_totals.setup_custom_fields",
	# Repair a desk Page whose record still names the module it was first
	# imported under: Frappe then looks for its .js in the wrong app and shows a
	# blank page. See page_modules.py.
	"isoft_customization.page_modules.sync_page_modules",
	# Pricing Rule Apply On "Item Group and Brand". See item_group_and_brand.py.
	"isoft_customization.item_group_and_brand.setup_property_setters",
	# Pricing Rule "Multi-buy (Buy X get Y)" + its row fields. See multi_buy_rule.py.
	"isoft_customization.multi_buy_rule.setup_custom_fields",
	# Sales Invoice "Reserve Stock" / Purchase Invoice "Order Stock" + indexes. See invoice_reservation.py.
	"isoft_customization.invoice_reservation.setup_custom_fields",
	# CC field on Auto Email Report. See auto_email_report_cc.py.
	"isoft_customization.auto_email_report_cc.setup_custom_fields",
	# Stock Settings "Leave automatic Material Requests as Draft". See reorder_draft.py.
	"isoft_customization.reorder_draft.setup_custom_fields",
	# Stock Settings "Allow editing submitted Material Requests". See material_request_items.py.
	"isoft_customization.material_request_items.setup_custom_fields",
]


# Pricing Rule "Multi-buy (Buy X get Y)": the engine wraps calculate_taxes_and_totals in
# before_validate (after keep_prices, so it sits on top) and lets go in validate. Appended
# to whatever the doctypes already have. See multi_buy.py.
def _append_doc_event(doctype, event, method):
	events = doc_events.setdefault(doctype, {})
	current = events.get(event)
	if not current:
		events[event] = [method]
	elif isinstance(current, str):
		events[event] = [current, method]
	elif method not in current:
		current.append(method)


# Invoice stock reservation: recompute the Bins of the invoice(s) a document settles, after core
# has updated delivered / received quantities. See invoice_reservation.py.
for _doctype, _method in (
	("Sales Invoice", "on_sales_invoice_event"),
	("Purchase Invoice", "on_purchase_invoice_event"),
	("Delivery Note", "on_delivery_note_event"),
	("Purchase Receipt", "on_purchase_receipt_event"),
):
	for _event in ("on_submit", "on_cancel"):
		_append_doc_event(_doctype, _event, "isoft_customization.invoice_reservation." + _method)

for _doctype in ("Quotation", "Sales Order", "Delivery Note", "Sales Invoice"):
	_append_doc_event(_doctype, "before_validate", "isoft_customization.multi_buy.before_validate")
	_append_doc_event(_doctype, "validate", "isoft_customization.multi_buy.release")

# Submitted invoices that reserve / order stock: indicator + Stop / Resume. See invoice_reservation.py.
for _doctype in ("Sales Invoice", "Purchase Invoice"):
	_current = doctype_js.get(_doctype)
	_js = "public/js/invoice_reservation.js"
	if not _current:
		doctype_js[_doctype] = _js
	elif isinstance(_current, str):
		doctype_js[_doctype] = [_current, _js]
	elif _js not in _current:
		_current.append(_js)

if isinstance(doctype_js["Stock Entry"], str):
	doctype_js["Stock Entry"] = [doctype_js["Stock Entry"]]
doctype_js["Stock Entry"].append("public/js/landed_cost_accounts.js")
# "Rebuild Ledger" on an invoice without ledger entries. See ledger_repair.py.
doctype_js["Sales Invoice"].append("public/js/ledger_repair.js")

# Desk forms show the multi-buy result while editing (see public/js/multi_buy.js).
for _doctype in ("Quotation", "Sales Order", "Delivery Note", "Sales Invoice"):
	_current = doctype_js.get(_doctype)
	_js = "public/js/multi_buy.js"
	if not _current:
		doctype_js[_doctype] = _js
	elif isinstance(_current, str):
		doctype_js[_doctype] = [_current, _js]
	elif _js not in _current:
		_current.append(_js)

# Quotation note -> "Additional Notes" on the Sales Invoice / Sales Order made from it.
# See quotation_notes.py.
for _doctype in ("Sales Invoice", "Sales Order"):
	_append_doc_event(_doctype, "set_missing_values", "isoft_customization.quotation_notes.copy_quotation_note")

# Stock Settings "Allow editing submitted Material Requests": the switch adds / removes
# Allow on Submit; the guard and the recalculation run on Update. See material_request_items.py.
_append_doc_event("Stock Settings", "on_update", "isoft_customization.material_request_items.apply_switch")
_append_doc_event("Material Request", "before_update_after_submit", "isoft_customization.material_request_items.before_update_after_submit")
_append_doc_event("Material Request", "on_update_after_submit", "isoft_customization.material_request_items.on_update_after_submit")

# Sales Invoice: credit limit (tills too) and serial count on save, quotation status.
_append_doc_event("Sales Invoice", "before_save", "isoft_customization.credit_limit.before_save")
_append_doc_event("Sales Invoice", "before_save", "isoft_customization.serial_count.before_save")
_append_doc_event("Sales Invoice", "on_submit", "isoft_customization.quotation_invoices.update_quotation_status")
_append_doc_event("Sales Invoice", "on_cancel", "isoft_customization.quotation_invoices.update_quotation_status")

for _doctype, _js in (
	("Quotation", "public/js/quotation_invoicing.js"),
	# Free description lines after an item.
	("Quotation", "public/js/extra_description_lines.js"),
	("Sales Invoice", "public/js/extra_description_lines.js"),
):
	doctype_js[_doctype].append(_js)
