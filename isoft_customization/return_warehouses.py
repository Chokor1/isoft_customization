"""Warehouse on sales returns: the user picks it, from the warehouses allowed for the company.

Stock Settings > Sales Return Settings. While the switch is off nothing changes, except
that a credit note takes the company's Default Warehouse for Sales Return: ERPNext looks
the company up only for delivery notes.

`apply()` wraps three ERPNext functions that fill the warehouse in. v13 has no hook there.
"""
import functools

import frappe
from frappe import _
from frappe.utils import cint

DOCTYPES = ("Sales Invoice", "Delivery Note")
_MARK = "_isoft_return_warehouse"


def is_forced(doctype, is_return):
	"""POS invoices are included: their returns are also raised from the desk."""
	return bool(
		cint(is_return)
		and doctype in DOCTYPES
		and cint(frappe.db.get_single_value("Stock Settings", "force_warehouse_selection_on_returns"))
	)


def get_allowed(company=None):
	"""Warehouses for one company, or {company: [warehouse]} for all. A company with no rows is unrestricted."""
	by_company = {}
	for row in frappe.get_cached_doc("Stock Settings").get("allowed_return_warehouses") or []:
		if row.warehouse and row.company:
			by_company.setdefault(row.company, []).append(row.warehouse)
	return by_company.get(company, []) if company else by_company


# ---- documents ----


def validate_return(doc, method=None):
	if not is_forced(doc.doctype, doc.get("is_return")):
		return
	if doc.doctype == "Sales Invoice" and not cint(doc.update_stock):
		return
	allowed = get_allowed(doc.company)
	if not allowed:
		return
	for row in doc.get("items"):
		if row.get("warehouse") and row.warehouse not in allowed:
			frappe.throw(
				_("Row #{0}: Warehouse {1} cannot be used on a return. Please select one of: {2}").format(
					row.idx, frappe.bold(row.warehouse), frappe.bold(", ".join(allowed))
				),
				title=_("Warehouse Not Allowed"),
			)


def validate_settings(doc, method=None):
	seen = set()
	for row in doc.get("allowed_return_warehouses") or []:
		if not row.company:
			frappe.throw(
				_("Row #{0}: Please set the Company for warehouse {1}.").format(row.idx, frappe.bold(row.warehouse)),
				title=_("Company Required"),
			)

		warehouse = frappe.db.get_value("Warehouse", row.warehouse, ["company", "is_group"], as_dict=True) or frappe._dict()
		if warehouse.company and warehouse.company != row.company:
			frappe.throw(
				_("Row #{0}: Warehouse {1} belongs to company {2}, not {3}.").format(
					row.idx, frappe.bold(row.warehouse), frappe.bold(warehouse.company), frappe.bold(row.company)
				),
				title=_("Incorrect Warehouse"),
			)

		if (row.company, row.warehouse) in seen:
			frappe.throw(
				_("Row #{0}: Warehouse {1} is listed more than once for company {2} in {3}").format(
					row.idx, frappe.bold(row.warehouse), frappe.bold(row.company), frappe.bold(_("Allowed Return Warehouses"))
				),
				title=_("Duplicate Warehouse"),
			)
		seen.add((row.company, row.warehouse))

		if warehouse.is_group:
			frappe.throw(
				_("Row #{0}: Group Warehouses cannot be used in transactions. Please remove {1} from {2}").format(
					row.idx, frappe.bold(row.warehouse), frappe.bold(_("Allowed Return Warehouses"))
				),
				title=_("Incorrect Warehouse"),
			)


def clear_boot_cache(doc, method=None):
	# The list reaches the forms through boot, which is cached per user.
	frappe.clear_cache()


def boot_session(bootinfo):
	if frappe.session.user == "Guest":
		return
	if cint(frappe.db.get_single_value("Stock Settings", "force_warehouse_selection_on_returns")):
		bootinfo.force_warehouse_selection_on_returns = 1
		bootinfo.allowed_return_warehouses = get_allowed()


# ---- where ERPNext fills the warehouse in ----


def apply(*args, **kwargs):
	from erpnext.accounts.doctype.sales_invoice.sales_invoice import SalesInvoice
	from erpnext.controllers import accounts_controller, sales_and_purchase_return
	from erpnext.stock import get_item_details

	if getattr(sales_and_purchase_return.make_return_doc, _MARK, False):
		return

	sales_and_purchase_return.make_return_doc = _wrap(sales_and_purchase_return.make_return_doc, _make_return_doc)
	get_item_details.get_item_warehouse = _wrap(get_item_details.get_item_warehouse, _get_item_warehouse)
	accounts_controller.get_item_warehouse = get_item_details.get_item_warehouse
	SalesInvoice.set_pos_fields = _wrap(SalesInvoice.set_pos_fields, _set_pos_fields)


def _wrap(original, wrapper):
	@functools.wraps(original)
	def wrapped(*args, **kwargs):
		return wrapper(original, *args, **kwargs)

	setattr(wrapped, _MARK, True)
	return wrapped


def _make_return_doc(original, doctype, source_name, target_doc=None, *args, **kwargs):
	doc = original(doctype, source_name, target_doc, *args, **kwargs)

	if is_forced(doctype, 1):
		for row in doc.get("items") or []:
			row.warehouse = None
	elif doctype in ("Sales Invoice", "POS Invoice"):
		default = frappe.get_cached_value("Company", doc.company, "default_warehouse_for_sales_return")
		if default:
			for row in doc.get("items") or []:
				row.warehouse = default
	return doc


def _get_item_warehouse(original, item, args, *rest, **kwargs):
	if is_forced(args.get("doctype"), args.get("is_return")):
		# Only a warehouse chosen on the document. The item's default would undo the blank.
		return args.get("warehouse") or args.get("set_warehouse")
	return original(item, args, *rest, **kwargs)


def _set_pos_fields(original, self, *args, **kwargs):
	if not is_forced(self.doctype, self.is_return):
		return original(self, *args, **kwargs)

	chosen = [(row, row.warehouse) for row in self.get("items")]
	try:
		return original(self, *args, **kwargs)
	finally:
		for row, warehouse in chosen:
			row.warehouse = warehouse
