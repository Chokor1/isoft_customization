# Copyright (c) 2026, Isoft and contributors
# For license information, please see license.txt
"""Manual Discounts and Price Changes: every submitted Sales Invoice line that was
sold below (or above) its price list, with who did it, when and how much it cost.

What counts as a change, per line:

* Discount -- the rate is below the line's own list price (discount % or amount).
  A discount that came from an applied Pricing Rule is not manual and is left out
  unless "Include Pricing Rule Discounts" is ticked.
* List price lowered / raised -- the list price on the line is not the price the
  price list held on that item when the invoice was made. Users can type over
  the list price on the line; this is how that shows up. The price list's price at
  the time is rebuilt from the Item Price change history (Version), so a price list
  updated after the invoice is not reported as a change.
* Rate above list price -- the line was sold dearer than its list price.
* Invoice discount -- an additional discount on the whole invoice (one row per
  invoice, no item).

"User" is the invoice's creator (for POS, the cashier). Lines copied from a
Delivery Note or Sales Order show that document under "From": the discount may
have been typed there.

All amounts are in company currency. "Reduction" is (price list price - rate) x qty:
positive when sold below the price list, negative when sold above it.
"""
import json
from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import cint, flt, get_datetime, getdate
from frappe.utils.data import get_number_format_info

GROUP_BY = {"User": "owner", "Customer": "customer", "Item": "item_code", "Invoice": "invoice", "Change": "change"}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if filters.from_date and filters.to_date and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date must be before To Date"))

	rows = get_rows(filters)
	group_by = GROUP_BY.get(filters.get("group_by") or "")
	if group_by:
		columns, data = group_columns(filters), group_rows(rows, group_by)
	else:
		columns, data = detail_columns(), rows
	return columns, data, None, get_chart(rows), get_summary(rows)


# ---------------------------------------------------------------- data


def get_rows(filters):
	lines = get_lines(filters)
	catalogue = CataloguePrices(lines)
	precision = cint(frappe.db.get_default("currency_precision")) or 2
	want = filters.get("change_type") or "All"
	min_disc = flt(filters.get("min_discount"))
	rows = []

	if want in ("All", "Discounts", "List price changes", "Price above list"):
		for ln in lines:
			row = line_row(ln, catalogue.price(ln), filters, precision)
			if not row:
				continue
			disc, listed, above = row.pop("_disc"), row.pop("_list"), row.pop("_above")
			if (want == "Discounts" and not disc) or (want == "List price changes" and not listed) \
					or (want == "Price above list" and not above):
				continue
			# the minimum applies to discounts; list price and above-list changes always show
			if min_disc and flt(row.discount_percent) < min_disc and not listed and not above:
				continue
			rows.append(row)

	if want in ("All", "Invoice discounts"):
		for inv in get_invoice_discounts(filters):
			if min_disc and flt(inv.discount_percent) and flt(inv.discount_percent) < min_disc:
				continue
			rows.append(inv)

	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	for r in rows:
		r.currency = currency
	rows.sort(key=lambda r: (str(r.get("creation")), r.get("invoice"), r.get("idx") or 0))
	return rows


def conditions(filters):
	cond = ["si.docstatus = 1", "si.company = %(company)s",
		"si.posting_date between %(from_date)s and %(to_date)s"]
	values = {"company": filters.company, "from_date": filters.from_date, "to_date": filters.to_date}
	channel = filters.get("channel") or "All"
	if channel == "POS":
		cond.append("si.is_pos = 1")
	elif channel == "Desk":
		cond.append("si.is_pos = 0")
	if not cint(filters.get("include_returns")):
		cond.append("si.is_return = 0")
	for field, column in (("user", "si.owner"), ("customer", "si.customer"), ("pos_profile", "si.pos_profile")):
		if filters.get(field):
			cond.append(f"{column} = %({field})s")
			values[field] = filters[field]
	return cond, values


def get_lines(filters):
	cond, values = conditions(filters)
	if filters.get("item_code"):
		cond.append("sii.item_code = %(item_code)s")
		values["item_code"] = filters.item_code
	return frappe.db.sql(f"""
		select
			si.name invoice, si.posting_date, si.creation, si.owner, si.is_pos, si.is_return, si.pos_profile,
			si.customer, si.customer_name, si.selling_price_list price_list, si.conversion_rate,
			si.plc_conversion_rate,
			sii.idx, sii.item_code, sii.item_name, sii.qty, sii.uom, sii.stock_uom, sii.conversion_factor,
			sii.price_list_rate, sii.rate, sii.net_amount, sii.base_net_amount,
			sii.discount_percentage, sii.pricing_rules, sii.delivery_note, sii.sales_order
		from `tabSales Invoice` si
		join `tabSales Invoice Item` sii on sii.parent = si.name and sii.parenttype = 'Sales Invoice'
		where {" and ".join(cond)}
		order by si.creation, sii.idx
	""", values, as_dict=True)


def line_row(ln, catalogue_price, filters, precision):
	conv = flt(ln.conversion_rate) or 1
	plr, rate, qty = flt(ln.price_list_rate), flt(ln.rate), flt(ln.qty)
	tol = 0.01 + abs(plr) * 1e-6
	from_rule = bool((ln.pricing_rules or "").strip())

	official = None
	if catalogue_price is not None:
		# price list price in invoice currency for this line's unit
		official = flt(catalogue_price * flt(ln.conversion_factor or 1) * flt(ln.plc_conversion_rate or 1) / conv, precision)

	kinds = []
	# a typed list price; rounding of a converted price (a few cents) is not a change
	list_changed = official is not None and abs(plr - official) > max(0.05, abs(official) * 0.0005)
	if list_changed:
		kinds.append(_("List price lowered") if plr < official else _("List price raised"))
	discounted = plr > 0 and rate < plr - tol
	if discounted:
		kinds.append(_("Pricing Rule discount") if from_rule else _("Discount"))
	above = plr > 0 and rate > plr + tol
	if above:
		kinds.append(_("Rate above list price"))
	if not plr and rate and official and abs(rate - official) > tol:
		kinds.append(_("Rate typed without list price"))
		list_changed = True

	if not kinds:
		return None
	if from_rule and discounted and not list_changed and not above and not cint(filters.get("include_pricing_rules")):
		return None

	reference = official if official is not None else plr
	discount_pct = (plr - rate) / plr * 100 if plr and discounted else 0
	return frappe._dict(
		creation=ln.creation, posting_date=ln.posting_date, invoice=ln.invoice, idx=ln.idx,
		channel=_("POS") if ln.is_pos else _("Not POS"), pos_profile=ln.pos_profile, owner=ln.owner,
		customer=ln.customer, customer_name=ln.customer_name,
		item_code=ln.item_code, item_name=ln.item_name, qty=qty, uom=ln.uom,
		change=" + ".join(kinds),
		catalogue_price=flt(official * conv, precision) if official is not None else None,
		list_price=flt(plr * conv, precision), rate=flt(rate * conv, precision),
		discount_percent=flt(discount_pct, 2),
		discount_value=flt((plr - rate) * qty * conv, precision) if discounted else 0,
		list_change_value=flt((plr - official) * qty * conv, precision) if list_changed and official is not None else 0,
		reduction=flt((reference - rate) * qty * conv, precision),
		net_amount=flt(ln.base_net_amount, precision),
		source=ln.delivery_note or ln.sales_order or "",
		source_type="Delivery Note" if ln.delivery_note else ("Sales Order" if ln.sales_order else ""),
		price_list=ln.price_list,
		_disc=discounted, _list=list_changed, _above=above,
	)


def get_invoice_discounts(filters):
	if filters.get("item_code"):
		return []
	cond, values = conditions(filters)
	rows = frappe.db.sql(f"""
		select si.name invoice, si.posting_date, si.creation, si.owner, si.is_pos, si.pos_profile,
			si.customer, si.customer_name, si.additional_discount_percentage, si.base_discount_amount,
			si.base_net_total, si.apply_discount_on, si.selling_price_list price_list
		from `tabSales Invoice` si
		where {" and ".join(cond)} and si.base_discount_amount != 0
		order by si.creation
	""", values, as_dict=True)
	out = []
	for r in rows:
		out.append(frappe._dict(
			creation=r.creation, posting_date=r.posting_date, invoice=r.invoice, idx=0,
			channel=_("POS") if r.is_pos else _("Not POS"), pos_profile=r.pos_profile, owner=r.owner,
			customer=r.customer, customer_name=r.customer_name, item_code=None,
			item_name=_("Whole invoice ({0})").format(_(r.apply_discount_on or "Grand Total")),
			change=_("Invoice discount"),
			discount_percent=flt(r.additional_discount_percentage, 2),
			discount_value=flt(r.base_discount_amount), list_change_value=0,
			reduction=flt(r.base_discount_amount), net_amount=flt(r.base_net_total),
			price_list=r.price_list,
		))
	return out


class CataloguePrices:
	"""The price list price of each line's item at the moment its invoice was made.

	Item Price rows are matched on price list, item, customer (a customer's own price
	wins) and validity dates; among several, the latest Valid From on or before the
	posting date wins (as ERPNext picks it), then one in the line's unit.
	The price at the invoice's creation is rebuilt by walking the Item Price's Version
	history: the first price change after the invoice holds the old price."""

	def __init__(self, lines):
		self.by_key = defaultdict(list)
		self.history = defaultdict(list)
		pairs = {(ln.item_code, ln.price_list) for ln in lines if ln.item_code and ln.price_list}
		if not pairs:
			return
		items = sorted({p[0] for p in pairs})
		since = min(get_datetime(ln.creation) for ln in lines)
		self.decimal = decimal_separator()
		names = []
		for chunk in chunks(items, 500):
			for ip in frappe.db.sql("""
				select name, item_code, price_list, price_list_rate, uom, customer, batch_no,
					valid_from, valid_upto, creation
				from `tabItem Price`
				where selling = 1 and item_code in %(items)s
			""", {"items": chunk}, as_dict=True):
				if (ip.item_code, ip.price_list) in pairs:
					self.by_key[(ip.item_code, ip.price_list)].append(ip)
					names.append(ip.name)
		for chunk in chunks(names, 500):
			for v in frappe.db.sql("""
				select docname, creation, data from `tabVersion`
				where ref_doctype = 'Item Price' and docname in %(names)s and creation > %(since)s
				order by creation
			""", {"names": chunk, "since": since}, as_dict=True):
				old = self.old_price(v.data)
				if old is not None:
					self.history[v.docname].append((get_datetime(v.creation), old))

	def old_price(self, data):
		try:
			changed = json.loads(data or "{}").get("changed") or []
		except ValueError:
			return None
		for field, old, _new in changed:
			if field == "price_list_rate":
				return parse_number(old, self.decimal)
		return None

	def price(self, ln):
		candidates = self.by_key.get((ln.item_code, ln.price_list))
		if not candidates:
			return None
		at, day = get_datetime(ln.creation), getdate(ln.posting_date)
		best, best_rank = None, None
		for ip in candidates:
			if ip.batch_no or get_datetime(ip.creation) > at:
				continue
			if ip.valid_from and getdate(ip.valid_from) > day:
				continue
			if ip.valid_upto and getdate(ip.valid_upto) < day:
				continue
			if ip.customer and ip.customer != ln.customer:
				continue
			if ip.uom and ip.uom not in (ln.uom, ln.stock_uom):
				continue
			in_line_uom = ip.uom == ln.uom and ln.uom != ln.stock_uom
			# as ERPNext: the customer's own price, then the latest Valid From on or before the date
			rank = (1 if ip.customer else 0, getdate(ip.valid_from or "1900-01-01"), 1 if in_line_uom else 0,
				get_datetime(ip.creation))
			if best_rank is None or rank > best_rank:
				best, best_rank = (ip, in_line_uom), rank
		if not best:
			return None
		ip, in_line_uom = best
		rate = flt(ip.price_list_rate)
		for when, old in self.history.get(ip.name, ()):
			if when > at:
				rate = old
				break
		if rate is None:
			return None
		# callers multiply by the line's conversion factor; a price already in the line's unit must not be
		return rate / flt(ln.conversion_factor or 1) if in_line_uom else rate


def decimal_separator():
	"""Version text is formatted with the system number format (not the currency's)."""
	fmt = frappe.db.get_default("number_format") or "#,###.##"
	return get_number_format_info(fmt)[0]


def parse_number(value, decimal="."):
	"""Version rows store currency as display text ("KZ 1 008,65", "AKZ 1,240.00").

	The separator followed by one or two final digits is the decimal one; a last group
	of three digits is ambiguous ("1,240") and is settled by the system number format."""
	if value is None or value == "":
		return None
	if isinstance(value, (int, float)):
		return flt(value)
	text = "".join(ch for ch in str(value) if ch.isdigit() or ch in ",.-")
	if not any(ch.isdigit() for ch in text):
		return None
	negative = text.startswith("-")
	text = text.strip("-")
	last = max(text.rfind(","), text.rfind("."))
	if last >= 0:
		tail = text[last + 1:]
		sep = text[last]
		is_decimal = len(tail) in (1, 2) or (len(tail) != 3 and tail.isdigit()) or (len(tail) == 3 and sep == decimal and text.count(sep) == 1)
		if is_decimal:
			text = "".join(ch for ch in text[:last] if ch.isdigit()) + "." + tail
		else:
			text = "".join(ch for ch in text if ch.isdigit())
	try:
		number = float(text)
	except ValueError:
		return None
	return -number if negative else number


def chunks(seq, size):
	seq = list(seq)
	for i in range(0, len(seq), size):
		yield seq[i:i + size]


# ---------------------------------------------------------------- columns and grouping


def detail_columns():
	cur = {"fieldtype": "Currency", "options": "currency"}
	return [
		{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 95},
		{"label": _("Invoice"), "fieldname": "invoice", "fieldtype": "Link", "options": "Sales Invoice", "width": 190},
		{"label": _("Channel"), "fieldname": "channel", "fieldtype": "Data", "width": 70},
		{"label": _("User"), "fieldname": "owner", "fieldtype": "Link", "options": "User", "width": 190},
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 130},
		{"label": _("Customer Name"), "fieldname": "customer_name", "fieldtype": "Data", "width": 160},
		{"label": _("Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 120},
		{"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 180},
		{"label": _("Change"), "fieldname": "change", "fieldtype": "Data", "width": 190},
		{"label": _("Qty"), "fieldname": "qty", "fieldtype": "Float", "width": 60},
		dict(cur, label=_("Price List Price"), fieldname="catalogue_price", width=115, disable_total=1),
		dict(cur, label=_("Line List Price"), fieldname="list_price", width=115, disable_total=1),
		dict(cur, label=_("Rate Sold"), fieldname="rate", width=110, disable_total=1),
		{"label": _("Discount %"), "fieldname": "discount_percent", "fieldtype": "Percent", "width": 85, "disable_total": 1},
		dict(cur, label=_("Discount Value"), fieldname="discount_value", width=120),
		dict(cur, label=_("List Price Change"), fieldname="list_change_value", width=120),
		dict(cur, label=_("Reduction"), fieldname="reduction", width=120),
		dict(cur, label=_("Net Amount"), fieldname="net_amount", width=120),
		{"label": _("From"), "fieldname": "source", "fieldtype": "Dynamic Link", "options": "source_type", "width": 150},
		{"label": _("POS Profile"), "fieldname": "pos_profile", "fieldtype": "Link", "options": "POS Profile", "width": 120},
		{"label": _("Source Type"), "fieldname": "source_type", "fieldtype": "Data", "hidden": 1},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]


def group_columns(filters):
	label = _(filters.get("group_by"))
	cur = {"fieldtype": "Currency", "options": "currency"}
	first = {"User": ("Link", "User"), "Customer": ("Link", "Customer"), "Item": ("Link", "Item"),
		"Invoice": ("Link", "Sales Invoice"), "Change": ("Data", None)}[filters.get("group_by")]
	col = {"label": label, "fieldname": "group", "fieldtype": first[0], "width": 220}
	if first[1]:
		col["options"] = first[1]
	return [
		col,
		{"label": _("Name"), "fieldname": "group_name", "fieldtype": "Data", "width": 180},
		{"label": _("Lines"), "fieldname": "lines", "fieldtype": "Int", "width": 70},
		{"label": _("Invoices"), "fieldname": "invoices", "fieldtype": "Int", "width": 80, "disable_total": 1},
		{"label": _("Avg Discount %"), "fieldname": "avg_discount", "fieldtype": "Percent", "width": 110, "disable_total": 1},
		{"label": _("Max Discount %"), "fieldname": "max_discount", "fieldtype": "Percent", "width": 110, "disable_total": 1},
		dict(cur, label=_("Discount Value"), fieldname="discount_value", width=130),
		dict(cur, label=_("List Price Change"), fieldname="list_change_value", width=130),
		dict(cur, label=_("Reduction"), fieldname="reduction", width=130),
		dict(cur, label=_("Net Amount"), fieldname="net_amount", width=130),
	]


def group_rows(rows, field):
	groups = {}
	for r in rows:
		key = r.get(field) or ""
		g = groups.get(key)
		if not g:
			g = groups[key] = frappe._dict(group=key, group_name="", lines=0, invoices=set(), discounts=[],
				max_discount=0, discount_value=0, list_change_value=0, reduction=0, net_amount=0)
			if field == "customer":
				g.group_name = r.get("customer_name")
			elif field == "item_code":
				g.group_name = r.get("item_name")
		g.lines += 1
		g.invoices.add(r.invoice)
		if flt(r.get("discount_percent")):
			g.discounts.append(flt(r.discount_percent))
			g.max_discount = max(g.max_discount, flt(r.discount_percent))
		for k in ("discount_value", "list_change_value", "reduction", "net_amount"):
			g[k] += flt(r.get(k))
	if field == "owner":
		names = dict(frappe.get_all("User", filters={"name": ("in", list(groups))}, fields=["name", "full_name"], as_list=1))
		for g in groups.values():
			g.group_name = names.get(g.group) or ""
	out = []
	for g in sorted(groups.values(), key=lambda g: -g.reduction):
		g.invoices = len(g.invoices)
		g.avg_discount = flt(sum(g.discounts) / len(g.discounts), 2) if g.discounts else 0
		del g["discounts"]
		out.append(g)
	return out


def get_chart(rows):
	by_user = defaultdict(float)
	for r in rows:
		by_user[r.owner] += flt(r.get("reduction"))
	top = sorted(by_user.items(), key=lambda kv: -kv[1])[:10]
	if not top:
		return None
	return {
		"data": {"labels": [u.split("@")[0] for u, _v in top],
			"datasets": [{"name": _("Reduction"), "values": [flt(v, 2) for _u, v in top]}]},
		"type": "bar", "fieldtype": "Currency", "colors": ["#e2711d"],
	}


def get_summary(rows):
	invoices = {r.invoice for r in rows}
	users = {r.owner for r in rows}
	return [
		{"label": _("Lines"), "value": len(rows), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Invoices"), "value": len(invoices), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Users"), "value": len(users), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Discount Value"), "value": sum(flt(r.get("discount_value")) for r in rows),
			"datatype": "Currency", "indicator": "Orange"},
		{"label": _("List Price Change"), "value": sum(flt(r.get("list_change_value")) for r in rows),
			"datatype": "Currency", "indicator": "Orange"},
		{"label": _("Total Reduction"), "value": sum(flt(r.get("reduction")) for r in rows),
			"datatype": "Currency", "indicator": "Red"},
	]
