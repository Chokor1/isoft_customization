# Copyright (c) 2026, Isoft and contributors
# For license information, please see license.txt

"""Profit per sold invoice line, at the cost recorded when the goods left.

Replaces the site query report "Items Profit", which priced every line at the
average of all stock movements the item ever had, so every date showed the same
cost. Here each line takes, in order:

1. Invoice stock  - the invoice's own Stock Ledger Entries (Update Stock).
2. Delivery Note  - the stock entries of the Delivery Note rows linked to the
                    line (invoice made from a DN, or DN made from the invoice),
                    pro rata to the invoiced quantity.
3. Service        - item that is not a stock item: cost 0.
4. Credit note with no goods back - cost 0 (price-only credit).
5. Not delivered yet - the valuation ERPNext stored on the line at invoice
                    time (Sales Invoice Item.incoming_rate).

Revenue is the line's net amount in company currency: after the invoice-level
discount, before taxes, independent of the selling unit.
"""

import frappe
from frappe import _
from frappe.utils import flt

SOURCES = {
	"invoice": _("Invoice stock"),
	"dn": _("Delivery Note"),
	"service": _("Service (no stock)"),
	"no_return": _("Credit note, no goods back"),
	"pending": _("Not delivered yet (cost at invoice)"),
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate(filters)
	rows = get_rows(filters)
	return get_columns(), rows, None, None, get_summary(rows)


def validate(filters):
	if not filters.get("company"):
		frappe.throw(_("Please select a Company"))
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Please set From Date and To Date"))
	if filters.from_date > filters.to_date:
		frappe.throw(_("From Date must be before To Date"))


def get_rows(filters):
	lines = get_lines(filters)
	if not lines:
		return []
	invoice_costs = get_invoice_stock_costs(lines)
	dn_costs = get_delivery_note_costs(lines)
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	precision = 2

	rows = []
	for ln in lines:
		qty = flt(ln.stock_qty)
		revenue = flt(ln.base_net_amount)
		if ln.row in invoice_costs:
			cost_total, source = invoice_costs[ln.row], "invoice"
		elif ln.row in dn_costs:
			cost_total, source = dn_costs[ln.row] * qty, "dn"
		elif not ln.is_stock_item and not ln.is_bundle:
			cost_total, source = 0.0, "service"
		elif ln.is_return:
			cost_total, source = 0.0, "no_return"
		else:
			cost_total, source = flt(ln.incoming_rate) * qty, "pending"
		cost_total = flt(cost_total, precision)
		profit = flt(revenue - cost_total, precision)
		rows.append(frappe._dict(
			posting_date=ln.posting_date,
			invoice=ln.invoice,
			item_code=ln.item_code,
			item_name=ln.item_name,
			item_group=ln.item_group,
			brand=ln.brand,
			qty=qty,
			rate=flt(revenue / qty, precision) if qty else 0,
			cost=flt(cost_total / qty, precision) if qty else 0,
			revenue=revenue,
			cost_total=cost_total,
			profit=profit,
			margin=margin(profit, revenue),
			customer=ln.customer,
			customer_name=ln.customer_name,
			cost_from=SOURCES[source],
			currency=currency,
		))
	return rows


def margin(profit, revenue):
	return flt(profit / revenue * 100, 2) if revenue else 0


def get_lines(filters):
	cond = [
		"si.docstatus = 1",
		"si.company = %(company)s",
		"si.posting_date between %(from_date)s and %(to_date)s",
	]
	if filters.get("item_code"):
		cond.append("sii.item_code = %(item_code)s")
	if filters.get("brand"):
		cond.append("sii.brand = %(brand)s")
	if filters.get("customer"):
		cond.append("si.customer = %(customer)s")
	if filters.get("item_group"):
		lft, rgt = frappe.db.get_value("Item Group", filters.item_group, ["lft", "rgt"]) or (0, 0)
		cond.append("""sii.item_group in (select name from `tabItem Group`
			where lft >= %(ig_lft)s and rgt <= %(ig_rgt)s)""")
		filters.ig_lft, filters.ig_rgt = lft, rgt
	if not filters.get("include_returns", 1):
		cond.append("si.is_return = 0")

	return frappe.db.sql(f"""
		select
			si.posting_date, si.name invoice, si.customer, si.customer_name, si.is_return,
			sii.name `row`, sii.item_code, sii.item_name, sii.item_group, sii.brand,
			sii.stock_qty, sii.base_net_amount, sii.incoming_rate,
			ifnull(item.is_stock_item, 0) is_stock_item,
			exists(select 1 from `tabProduct Bundle` pb where pb.new_item_code = sii.item_code) is_bundle
		from `tabSales Invoice` si
		join `tabSales Invoice Item` sii on sii.parent = si.name and sii.parenttype = 'Sales Invoice'
		left join `tabItem` item on item.name = sii.item_code
		where {" and ".join(cond)}
		order by si.posting_date, si.posting_time, si.name, sii.idx
	""", filters, as_dict=True)


def get_invoice_stock_costs(lines):
	"""Cost booked by the invoice itself (Update Stock), per invoice row.

	Stock entries of bundle components carry the bundle row's name, so a
	bundle line gets the sum of its components."""
	costs = {}
	invoices = sorted({ln.invoice for ln in lines})
	for chunk in chunks(invoices, 500):
		for r in frappe.db.sql("""
			select voucher_detail_no, sum(stock_value_difference) svd
			from `tabStock Ledger Entry`
			where voucher_type = 'Sales Invoice' and voucher_no in %(v)s and is_cancelled = 0
			group by voucher_detail_no
		""", {"v": chunk}, as_dict=True):
			costs[r.voucher_detail_no] = -flt(r.svd)
	return costs


def get_delivery_note_costs(lines):
	"""Cost per stock unit from the Delivery Note rows linked to each invoice row.

	Links: Sales Invoice Item.dn_detail (invoice made from a DN) and
	Delivery Note Item.si_detail (DN made from the invoice). The cost of the DN
	rows is spread over their quantity, so partial billing takes its share."""
	rows = [ln.row for ln in lines]
	links = {}  # invoice row -> {dn row: dn stock qty}
	for chunk in chunks(rows, 500):
		for r in frappe.db.sql("""
			select sii.name si_row, dni.name dn_row, dni.stock_qty
			from `tabSales Invoice Item` sii
			join `tabDelivery Note Item` dni on dni.name = sii.dn_detail
			where sii.name in %(rows)s and dni.docstatus = 1
			union
			select dni.si_detail si_row, dni.name dn_row, dni.stock_qty
			from `tabDelivery Note Item` dni
			where dni.si_detail in %(rows)s and dni.docstatus = 1
		""", {"rows": chunk}, as_dict=True):
			links.setdefault(r.si_row, {})[r.dn_row] = flt(r.stock_qty)
	if not links:
		return {}

	dn_value = {}
	dn_rows = sorted({d for m in links.values() for d in m})
	for chunk in chunks(dn_rows, 500):
		for r in frappe.db.sql("""
			select voucher_detail_no, sum(stock_value_difference) svd
			from `tabStock Ledger Entry`
			where voucher_type = 'Delivery Note' and voucher_detail_no in %(rows)s and is_cancelled = 0
			group by voucher_detail_no
		""", {"rows": chunk}, as_dict=True):
			dn_value[r.voucher_detail_no] = -flt(r.svd)

	unit_costs = {}
	for si_row, dns in links.items():
		moved = {d: q for d, q in dns.items() if d in dn_value}
		qty = sum(moved.values())
		if moved and qty:
			unit_costs[si_row] = sum(dn_value[d] for d in moved) / qty
	return unit_costs


def chunks(seq, size):
	for i in range(0, len(seq), size):
		yield seq[i:i + size]


def get_columns():
	return [
		{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 95},
		{"label": _("Sales Invoice"), "fieldname": "invoice", "fieldtype": "Link", "options": "Sales Invoice", "width": 170},
		{"label": _("Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 130},
		{"label": _("Description"), "fieldname": "item_name", "fieldtype": "Data", "width": 220},
		{"label": _("Category"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 130},
		{"label": _("Brand"), "fieldname": "brand", "fieldtype": "Link", "options": "Brand", "width": 100},
		{"label": _("Qty"), "fieldname": "qty", "fieldtype": "Float", "width": 70},
		{"label": _("Rate"), "fieldname": "rate", "fieldtype": "Currency", "options": "currency", "width": 120, "disable_total": 1},
		{"label": _("Cost"), "fieldname": "cost", "fieldtype": "Currency", "options": "currency", "width": 120, "disable_total": 1},
		{"label": _("Revenue Total"), "fieldname": "revenue", "fieldtype": "Currency", "options": "currency", "width": 135},
		{"label": _("Cost Total"), "fieldname": "cost_total", "fieldtype": "Currency", "options": "currency", "width": 135},
		{"label": _("Profit Total"), "fieldname": "profit", "fieldtype": "Currency", "options": "currency", "width": 135},
		{"label": _("Margin %"), "fieldname": "margin", "fieldtype": "Percent", "width": 85, "disable_total": 1},
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 110},
		{"label": _("Customer Name"), "fieldname": "customer_name", "fieldtype": "Data", "width": 180},
		{"label": _("Cost From"), "fieldname": "cost_from", "fieldtype": "Data", "width": 190},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]


def get_summary(rows):
	if not rows:
		return []
	currency = rows[0].currency
	revenue = sum(r.revenue for r in rows)
	cost = sum(r.cost_total for r in rows)
	profit = revenue - cost
	return [
		{"value": revenue, "label": _("Revenue"), "datatype": "Currency", "currency": currency},
		{"value": cost, "label": _("Cost"), "datatype": "Currency", "currency": currency},
		{"value": profit, "label": _("Profit"), "datatype": "Currency", "currency": currency,
			"indicator": "Green" if profit >= 0 else "Red"},
		{"value": margin(profit, revenue), "label": _("Margin %"), "datatype": "Percent"},
	]
