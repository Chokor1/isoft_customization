# Copyright (c) 2026, Isoft and contributors
# For license information, please see license.txt
"""Items Not Reconciled: the stock items that no submitted Stock Reconciliation
counted between From Date and To Date.

Based On
* Item and Warehouse (default) -- one row per item and warehouse. The pair counts
  as reconciled only when a reconciliation in the period has a line for that item
  in that warehouse.
* Item -- one row per item. The item counts as reconciled when a reconciliation in
  the period counted it in any warehouse in scope.

Show
* Items With Stock (default) -- only what holds stock (positive or negative) on
  the To Date: the things a count should have covered.
* All Stock Items -- also items/warehouses at zero (warehouse basis: every pair
  that ever had a movement or a Bin; item basis: every enabled stock item).

Quantities and values are the stock on the To Date, from the stock ledger. Last
Reconciliation is the most recent submitted reconciliation of the row on or before
the To Date, which for a row listed here is always before the period ("Never" when
there is none). Both reconciliation purposes (Stock Reconciliation and Opening
Stock) count, as does a line whose counted quantity equalled the system quantity.
"""
import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, getdate

ITEM_AND_WAREHOUSE = "Item and Warehouse"
ITEM = "Item"
WITH_STOCK = "Items With Stock"
ALL_ITEMS = "All Stock Items"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate(filters)
	rows, in_scope = get_rows(filters)
	return get_columns(filters), rows, None, None, get_summary(rows, in_scope, filters)


def validate(filters):
	for field in ("company", "from_date", "to_date"):
		if not filters.get(field):
			frappe.throw(_("{0} is mandatory").format(_(frappe.unscrub(field))))
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date must be before To Date"))
	if filters.warehouse and frappe.db.get_value("Warehouse", filters.warehouse, "company") != filters.company:
		frappe.throw(_("Warehouse {0} does not belong to company {1}").format(filters.warehouse, filters.company))
	filters.based_on = filters.based_on or ITEM_AND_WAREHOUSE
	filters.show = filters.show or WITH_STOCK


# ---------------------------------------------------------------- data


def get_rows(filters):
	"""(rows not reconciled, how many rows were in scope before dropping the reconciled ones)"""
	warehouses = get_warehouses(filters)
	if not warehouses:
		return [], 0
	items = get_items(filters)
	if not items:
		return [], 0

	stock = get_stock(filters, warehouses, items)  # {(item, wh): (qty, value)}
	recos = get_reconciliations(filters, warehouses, items)  # {(item, wh): {...}}

	if filters.based_on == ITEM:
		return item_rows(filters, items, stock, recos)
	return warehouse_rows(filters, items, warehouses, stock, recos)


def warehouse_rows(filters, items, warehouses, stock, recos):
	pairs = {pair for pair, (qty, value) in stock.items() if flt(qty) or flt(value)}
	if filters.show == ALL_ITEMS:
		pairs |= set(stock)
		pairs |= set(get_bins(warehouses, items))
		pairs = {p for p in pairs if not items[p[0]].disabled or p in stock and flt(stock[p][0])}

	rows = []
	for item_code, warehouse in pairs:
		reco = recos.get((item_code, warehouse)) or {}
		if reco.get("in_period"):
			continue
		qty, value = stock.get((item_code, warehouse), (0, 0))
		rows.append(make_row(filters, items[item_code], qty, value, reco, warehouse=warehouse))
	return sort_rows(rows), len(pairs)


def item_rows(filters, items, stock, recos):
	totals = {}  # item: [qty, value, warehouses with stock]
	for (item_code, _warehouse), (qty, value) in stock.items():
		t = totals.setdefault(item_code, [0.0, 0.0, 0])
		t[0] += flt(qty)
		t[1] += flt(value)
		t[2] += 1 if flt(qty) else 0

	reconciled, last = set(), {}
	for (item_code, _warehouse), reco in recos.items():
		if reco.get("in_period"):
			reconciled.add(item_code)
		if reco.get("last_date") and (
			item_code not in last or (reco["last_date"], reco["last_voucher"]) > (last[item_code]["last_date"], last[item_code]["last_voucher"])
		):
			last[item_code] = reco

	if filters.show == ALL_ITEMS:
		candidates = {i for i, d in items.items() if not d.disabled} | {i for i, t in totals.items() if t[0]}
	else:
		candidates = {i for i, t in totals.items() if t[0] or t[1]}

	rows = []
	for item_code in candidates - reconciled:
		qty, value, wh_count = totals.get(item_code, (0, 0, 0))
		row = make_row(filters, items[item_code], qty, value, last.get(item_code) or {})
		row["warehouse_count"] = wh_count
		rows.append(row)
	return sort_rows(rows), len(candidates)


def make_row(filters, item, qty, value, reco, warehouse=None):
	last_date = reco.get("last_date")
	row = {
		"item_code": item.name,
		"item_name": item.item_name,
		"item_group": item.item_group,
		"brand": item.brand,
		"stock_uom": item.stock_uom,
		"qty": flt(qty),
		"valuation_rate": flt(value) / flt(qty) if flt(qty) else 0,
		"stock_value": flt(value),
		"last_reconciliation_date": last_date,
		"last_reconciliation": reco.get("last_voucher"),
		"days_since": date_diff(filters.to_date, last_date) if last_date else None,
	}
	if warehouse:
		row["warehouse"] = warehouse
	return row


def sort_rows(rows):
	# The most valuable uncounted stock first.
	return sorted(rows, key=lambda r: (-abs(r["stock_value"]), r["item_code"], r.get("warehouse") or ""))


def get_warehouses(filters):
	conditions, values = ["w.company = %(company)s", "w.is_group = 0"], {"company": filters.company}
	if filters.warehouse:
		lft, rgt = frappe.db.get_value("Warehouse", filters.warehouse, ["lft", "rgt"])
		conditions.append("w.lft >= %(lft)s and w.rgt <= %(rgt)s")
		values.update(lft=lft, rgt=rgt)
	return frappe.db.sql_list(
		"select w.name from `tabWarehouse` w where {}".format(" and ".join(conditions)), values
	)


def get_items(filters):
	conditions, values = item_conditions(filters)
	rows = frappe.db.sql(
		"""select i.name, i.item_name, i.item_group, i.brand, i.stock_uom, i.disabled
		from `tabItem` i where {}""".format(conditions),
		values,
		as_dict=True,
	)
	return {r.name: r for r in rows}


def item_conditions(filters):
	conditions, values = ["i.is_stock_item = 1", "i.has_variants = 0"], {}
	if filters.item_code:
		conditions.append("i.name = %(item_code)s")
		values["item_code"] = filters.item_code
	if filters.brand:
		conditions.append("i.brand = %(brand)s")
		values["brand"] = filters.brand
	if filters.item_group:
		lft, rgt = frappe.db.get_value("Item Group", filters.item_group, ["lft", "rgt"])
		conditions.append(
			"exists (select 1 from `tabItem Group` ig where ig.name = i.item_group and ig.lft >= %(ig_lft)s and ig.rgt <= %(ig_rgt)s)"
		)
		values.update(ig_lft=lft, ig_rgt=rgt)
	return " and ".join(conditions), values


def get_stock(filters, warehouses, items):
	"""Quantity and value of every item/warehouse on the To Date: its last ledger entry."""
	conditions, values = item_conditions(filters)
	values.update(to_date=filters.to_date, warehouses=warehouses)
	rows = frappe.db.sql(
		"""select item_code, warehouse, qty_after_transaction, stock_value from (
			select sle.item_code, sle.warehouse, sle.qty_after_transaction, sle.stock_value,
				row_number() over (partition by sle.item_code, sle.warehouse
					order by sle.posting_date desc, sle.posting_time desc, sle.creation desc) as rn
			from `tabStock Ledger Entry` sle
			where sle.is_cancelled = 0 and sle.posting_date <= %(to_date)s
				and sle.warehouse in %(warehouses)s
				and sle.item_code in (select i.name from `tabItem` i where {})
		) t where rn = 1""".format(conditions),
		values,
	)
	return {(r[0], r[1]): (flt(r[2]), flt(r[3])) for r in rows if r[0] in items}


def get_bins(warehouses, items):
	return [
		(r[0], r[1])
		for r in frappe.db.sql(
			"select item_code, warehouse from `tabBin` where warehouse in %(warehouses)s",
			{"warehouses": warehouses},
		)
		if r[0] in items
	]


def get_reconciliations(filters, warehouses, items):
	"""Per item/warehouse: counted in the period? and the last reconciliation up to the To Date."""
	rows = frappe.db.sql(
		"""select sri.item_code, sri.warehouse, sr.name, sr.posting_date, sr.posting_time
		from `tabStock Reconciliation Item` sri
		inner join `tabStock Reconciliation` sr on sr.name = sri.parent
		where sr.docstatus = 1 and sr.company = %(company)s
			and sr.posting_date <= %(to_date)s
			and sri.warehouse in %(warehouses)s
		order by sr.posting_date, sr.posting_time, sr.name""",
		{"company": filters.company, "to_date": filters.to_date, "warehouses": warehouses},
		as_dict=True,
	)
	from_date = getdate(filters.from_date)
	out = {}
	for r in rows:
		if r.item_code not in items:
			continue
		reco = out.setdefault((r.item_code, r.warehouse), {})
		# rows come oldest first: the last one written is the latest
		reco["last_date"] = r.posting_date
		reco["last_voucher"] = r.name
		if getdate(r.posting_date) >= from_date:
			reco["in_period"] = True
	return out


# ---------------------------------------------------------------- layout


def get_columns(filters):
	columns = [
		{"label": _("Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 140},
		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 220},
		{"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 140},
		{"label": _("Brand"), "fieldname": "brand", "fieldtype": "Link", "options": "Brand", "width": 110},
	]
	if (filters.based_on or ITEM_AND_WAREHOUSE) == ITEM:
		columns.append({"label": _("Warehouses with Stock"), "fieldname": "warehouse_count", "fieldtype": "Int", "width": 110})
	else:
		columns.append({"label": _("Warehouse"), "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 180})
	columns += [
		{"label": _("UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 70},
		{"label": _("Qty on To Date"), "fieldname": "qty", "fieldtype": "Float", "width": 110},
		{"label": _("Valuation Rate"), "fieldname": "valuation_rate", "fieldtype": "Currency", "width": 120},
		{"label": _("Stock Value"), "fieldname": "stock_value", "fieldtype": "Currency", "width": 130},
		{"label": _("Last Reconciliation Date"), "fieldname": "last_reconciliation_date", "fieldtype": "Date", "width": 120},
		{"label": _("Last Reconciliation"), "fieldname": "last_reconciliation", "fieldtype": "Link", "options": "Stock Reconciliation", "width": 150},
		{"label": _("Days Since Last Reconciliation"), "fieldname": "days_since", "fieldtype": "Int", "width": 110},
	]
	return columns


def get_summary(rows, in_scope, filters):
	missing = len(rows)
	counted = max(in_scope - missing, 0)
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	what = _("Items") if filters.based_on == ITEM else _("Item / Warehouse pairs")
	return [
		{"label": _("{0} in scope").format(what), "value": in_scope, "datatype": "Int", "indicator": "Blue"},
		{"label": _("Reconciled in period"), "value": counted, "datatype": "Int", "indicator": "Green"},
		{"label": _("Not reconciled"), "value": missing, "datatype": "Int", "indicator": "Red" if missing else "Green"},
		{
			"label": _("Coverage"),
			"value": "{:.1f}%".format(100.0 * counted / in_scope) if in_scope else "-",
			"datatype": "Data",
			"indicator": "Blue",
		},
		{
			"label": _("Stock value not reconciled"),
			"value": sum(flt(r["stock_value"]) for r in rows),
			"datatype": "Currency",
			"currency": currency,
			"indicator": "Red" if missing else "Green",
		},
	]

