"""Move Stock window: the quantity may be in any unit of the item.

ERPNext's window has no unit and books the number in the stock unit. The field is added by
public/js/move_stock.js; this takes it to the Stock Entry row.
"""
import frappe
from frappe.utils import cint


@frappe.whitelist()
def make_stock_entry(**args):
	from erpnext.stock.doctype.stock_entry.stock_entry_utils import make_stock_entry as original
	from erpnext.stock.get_item_details import get_conversion_factor

	args.pop("cmd", None)
	uom = args.pop("uom", None)
	if not uom:
		return original(**args)

	item = args.get("item_code") or args.get("item")
	args["conversion_factor"] = get_conversion_factor(item, uom).get("conversion_factor")
	entry = original(**dict(args, do_not_save=1))
	entry.items[0].uom = uom
	if not cint(args.get("do_not_save")):
		entry.insert()
		if not cint(args.get("do_not_submit")):
			entry.submit()
	return entry


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def item_uoms(doctype, txt, searchfield, start, page_len, filters):
	"""Units the item can be moved in: its stock unit and those with a conversion."""
	return frappe.db.sql(
		"""
		select uom from (
			select uom from `tabUOM Conversion Detail` where parenttype = 'Item' and parent = %(item)s
			union select stock_uom from `tabItem` where name = %(item)s
		) units
		where uom like %(txt)s order by uom limit %(start)s, %(page_len)s
		""",
		{
			"item": filters.get("item_code"),
			"txt": "%{0}%".format(txt),
			"start": start,
			"page_len": page_len,
		},
	)
