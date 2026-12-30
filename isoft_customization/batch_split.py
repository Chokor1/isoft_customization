"""Batch > Split, also into a batch that already exists."""
import frappe
from frappe import _
from frappe.utils import flt


@frappe.whitelist()
def split_batch(batch_no, item_code, warehouse, qty, new_batch_id=None):
	"""Same address and answer as ERPNext's own function (override_whitelisted_methods)."""
	target = new_batch_id and frappe.db.exists("Batch", {"batch_id": new_batch_id, "item": item_code})
	if target == batch_no:
		frappe.throw(_("Choose another batch: {0} is the batch being split.").format(frappe.bold(batch_no)))
	if not target:
		target = frappe.get_doc({"doctype": "Batch", "item": item_code, "batch_id": new_batch_id}).insert().name

	company = frappe.db.get_value(
		"Stock Ledger Entry", {"item_code": item_code, "batch_no": batch_no, "warehouse": warehouse}, "company"
	)
	account = frappe.get_cached_value("Company", company, "stock_adjustment_account")
	if not account:
		frappe.throw(
			_("Please enter <b>Difference Account</b> or set default <b>Stock Adjustment Account</b> for company {0}").format(company),
			title=_("Missing Account"),
		)

	uom = frappe.get_cached_value("Item", item_code, "stock_uom")
	row = {
		"item_code": item_code, "qty": flt(qty), "uom": uom, "stock_uom": uom,
		"conversion_factor": 1.0, "expense_account": account,
	}
	stock_entry = frappe.get_doc({
		"doctype": "Stock Entry",
		"purpose": "Repack",
		"company": company,
		"items": [
			dict(row, s_warehouse=warehouse, batch_no=batch_no),
			dict(row, t_warehouse=warehouse, batch_no=target),
		],
	})
	stock_entry.set_stock_entry_type()
	stock_entry.insert()
	stock_entry.submit()
	return target
