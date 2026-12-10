# Copyright (c) 2026, Isoft and contributors
# For license information, please see license.txt
"""Manual Discounts and Price Changes: each submitted Sales Invoice line next to what
the system defined for it, so every discount or price typed by hand stands out.

Per line, three pairs of figures (company currency):

* Defined -- the price list price of the item when the invoice was made, and the
  discount of the Pricing Rule that applies to the line (0% when none; a multi-buy line
  counts its multi-buy discount). A line that does not record its rule (POS Awesome
  never does) is checked with ERPNext's pricing rule engine. The price list price is rebuilt from the Item
  Price change history (Version), so a price list updated after the invoice does
  not show as a change.
* Invoiced -- the list price on the line and the discount actually given. Users can
  type over both; that is what this report is for.
* Difference -- the discount points given beyond the defined one, and the money:
  (rate sold - defined net rate) x qty. Negative means sold for less than defined.

Only lines whose sold rate differs from the defined net rate are listed (an item
with no price list price at all has nothing defined and is left out), plus one
row per invoice that has a discount on the whole invoice. "User" is the invoice's
creator (the cashier, for POS). The branch is the POS Profile's branch (or a Branch
named like the POS Profile), else the invoice's own Branch field.

The screen shows the grid; "Download Excel" gives the same rows in the branch /
date-range layout with Defined / Invoiced / Difference header groups.
"""
import json
from collections import defaultdict
from io import BytesIO

import frappe
from frappe import _
from frappe.utils import cint, flt, format_date, get_datetime, getdate
from frappe.utils.data import get_number_format_info

REPORT = "Manual Discounts and Price Changes"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate(filters)
	rows = get_rows(filters)
	return get_columns(), rows, None, None, get_summary(rows)


def validate(filters):
	for field in ("company", "from_date", "to_date"):
		if not filters.get(field):
			frappe.throw(_("{0} is mandatory").format(_(frappe.unscrub(field))))
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date must be before To Date"))


# ---------------------------------------------------------------- data


def get_rows(filters):
	precision = cint(frappe.db.get_default("currency_precision")) or 2
	lines = get_lines(filters)
	branches = invoice_branches(lines)
	if filters.get("branch"):
		lines = [ln for ln in lines if branches.get(ln.invoice) == filters.branch]
	catalogue = CataloguePrices(lines)
	rules = RuleDiscounts(lines)
	matcher = RuleMatcher(lines)
	barcodes = item_barcodes(lines)

	rows = []
	for ln in lines:
		price = catalogue.price(ln)
		row = line_row(ln, price, rules.discount(ln), barcodes, precision)
		if row and not rules.names(ln):
			# POS Awesome (and some desk flows) apply a rule's discount without recording
			# the rule on the line: ask ERPNext which rule applies, then judge again
			found = matcher.match(ln)
			rules.load(found)
			if found:
				row = line_row(ln, price, rules.discount(ln, found), barcodes, precision)
		if row:
			rows.append(row)
	if not filters.get("item_code"):
		invoices = get_invoice_discounts(filters)
		inv_branches = invoice_branches(invoices)
		for inv in invoices:
			if filters.get("branch") and inv_branches.get(inv.invoice) != filters.branch:
				continue
			rows.append(invoice_row(inv, precision))

	rows.sort(key=lambda r: (str(r.pop("_creation")), r.invoice, r.pop("_idx")))
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	for r in rows:
		r.currency = currency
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
	has = frappe.get_meta("Sales Invoice Item").has_field
	multibuy = "sii.isoft_multibuy_pct, sii.isoft_multibuy_units" if has("isoft_multibuy_pct") \
		else "0 isoft_multibuy_pct, 0 isoft_multibuy_units"
	branch = "si.branch" if frappe.get_meta("Sales Invoice").has_field("branch") else "null"
	return frappe.db.sql(f"""
		select
			si.name invoice, si.posting_date, si.creation, si.owner, si.is_pos, si.pos_profile, {branch} branch,
			si.customer, si.customer_name, si.company, si.currency, si.price_list_currency, si.selling_price_list price_list,
			si.conversion_rate, si.plc_conversion_rate, sii.warehouse, sii.stock_qty,
			sii.idx, sii.item_code, sii.item_name, sii.barcode, sii.qty, sii.uom, sii.stock_uom,
			sii.conversion_factor, sii.price_list_rate, sii.rate, sii.discount_percentage, sii.pricing_rules, {multibuy}
		from `tabSales Invoice` si
		join `tabSales Invoice Item` sii on sii.parent = si.name and sii.parenttype = 'Sales Invoice'
		where {" and ".join(cond)}
		order by si.creation, sii.idx
	""", values, as_dict=True)


def get_invoice_discounts(filters):
	cond, values = conditions(filters)
	branch = "si.branch" if frappe.get_meta("Sales Invoice").has_field("branch") else "null"
	return frappe.db.sql(f"""
		select si.name invoice, si.posting_date, si.creation, si.owner, si.pos_profile, {branch} branch,
			si.customer, si.customer_name,
			si.additional_discount_percentage, si.base_discount_amount, si.apply_discount_on,
			si.base_net_total, si.base_grand_total
		from `tabSales Invoice` si
		where {" and ".join(cond)} and si.base_discount_amount != 0
	""", values, as_dict=True)


def invoice_branches(rows):
	"""invoice -> branch: the POS Profile's branch, a Branch named like the profile, else the invoice's."""
	profiles = {r.pos_profile for r in rows if r.get("pos_profile")}
	profile_branch = {}
	if profiles:
		known = set(frappe.get_all("Branch", pluck="name"))
		has_branch = frappe.get_meta("POS Profile").has_field("branch")
		for p in frappe.get_all("POS Profile", filters={"name": ("in", list(profiles))},
				fields=["name", "branch"] if has_branch else ["name"]):
			profile_branch[p.name] = p.get("branch") or (p.name if p.name in known else None)
	return {r.invoice: profile_branch.get(r.get("pos_profile")) or r.get("branch") or "" for r in rows}


def item_barcodes(lines):
	"""item -> its first barcode, for lines that were not scanned."""
	items = sorted({ln.item_code for ln in lines if ln.item_code and not ln.barcode})
	found = {}
	for chunk in chunks(items, 500):
		for b in frappe.db.sql("""
			select parent, barcode from `tabItem Barcode`
			where parent in %(items)s and parenttype = 'Item' order by idx
		""", {"items": chunk}, as_dict=True):
			found.setdefault(b.parent, b.barcode)
	return found


def line_row(ln, catalogue_price, rule, barcodes, precision):
	conv = flt(ln.conversion_rate) or 1
	plr, rate, qty = flt(ln.price_list_rate), flt(ln.rate), flt(ln.qty)

	# defined: price list price at the time (else the line's own), less the Pricing Rule
	if rule.get("rate"):
		def_price = flt(rule["rate"]) * flt(ln.conversion_factor or 1)
	elif catalogue_price is not None:
		def_price = catalogue_price * flt(ln.conversion_factor or 1) * flt(ln.plc_conversion_rate or 1) / conv
	else:
		def_price = plr
	if def_price <= 0:
		return None   # no price defined anywhere: nothing to compare the sold rate with
	def_pct = flt(rule.get("pct"))
	if flt(ln.isoft_multibuy_pct) and qty:
		def_pct = flt(ln.isoft_multibuy_pct) * min(flt(ln.isoft_multibuy_units), qty) / qty
	def_net = def_price * (1 - def_pct / 100) - flt(rule.get("amount"))

	inv_price = plr or rate
	inv_pct = (plr - rate) / plr * 100 if plr else 0

	# a few cents of rounding on a converted price is not a change
	if abs(rate - def_net) <= max(0.05, abs(def_net) * 0.0005):
		return None

	barcode = ln.barcode or barcodes.get(ln.item_code) or ""

	return frappe._dict(
		_creation=ln.creation, _idx=ln.idx,
		posting_date=ln.posting_date, invoice=ln.invoice, item_code=ln.item_code, barcode=barcode,
		item_name=ln.item_name, qty=qty,
		defined_discount=flt(def_pct, 2), defined_rate=flt(def_price * conv, precision),
		invoiced_discount=flt(inv_pct, 2), invoiced_rate=flt(inv_price * conv, precision),
		difference_discount=flt(inv_pct - def_pct, 2),
		difference_amount=flt((rate - def_net) * qty * conv, precision),
		owner=ln.owner, customer=ln.customer, customer_name=ln.customer_name,
	)


def invoice_row(inv, precision):
	discount = flt(inv.base_discount_amount)
	base = flt(inv.base_grand_total if inv.apply_discount_on == "Grand Total" else inv.base_net_total) + discount
	pct = flt(inv.additional_discount_percentage) or (discount / base * 100 if base else 0)
	return frappe._dict(
		_creation=inv.creation, _idx=9999,
		posting_date=inv.posting_date, invoice=inv.invoice, item_code=None, barcode=None,
		item_name=_("Discount on the whole invoice ({0})").format(_(inv.apply_discount_on or "Grand Total")),
		qty=None,
		defined_discount=0, defined_rate=flt(base, precision),
		invoiced_discount=flt(pct, 2), invoiced_rate=flt(base, precision),
		difference_discount=flt(pct, 2), difference_amount=flt(-discount, precision),
		owner=inv.owner, customer=inv.customer, customer_name=inv.customer_name,
	)


class RuleDiscounts:
	"""The discount a line's Pricing Rules define: a percentage, an amount per unit, or a
	fixed rate. Product (free item) rules define no price discount.

	The rules are the ones recorded on the line; RuleMatcher finds them for a line that
	records none."""

	def __init__(self, lines):
		from erpnext.accounts.doctype.pricing_rule.utils import get_applied_pricing_rules
		self.applied = get_applied_pricing_rules
		self.rules = {}
		names = set()
		for ln in lines:
			names.update(self.names(ln))
		self.load(names)

	def load(self, names):
		names = [n for n in names if n not in self.rules]
		if names:
			for r in frappe.get_all("Pricing Rule", filters={"name": ("in", names)},
					fields=["name", "price_or_product_discount", "rate_or_discount", "rate",
						"discount_percentage", "discount_amount"]):
				self.rules[r.name] = r

	def names(self, ln):
		try:
			return [n.strip() for n in self.applied((ln.pricing_rules or "").strip()) if n and n.strip()]
		except ValueError:
			return []

	def discount(self, ln, names=None):
		out = {"pct": 0.0, "amount": 0.0, "rate": 0.0}
		for name in (names if names is not None else self.names(ln)):
			r = self.rules.get(name)
			if not r or r.price_or_product_discount == "Product":
				continue
			if r.rate_or_discount == "Rate" and flt(r.rate):
				out["rate"] = flt(r.rate)
			elif r.rate_or_discount == "Discount Percentage":
				out["pct"] += flt(r.discount_percentage)
			elif r.rate_or_discount == "Discount Amount":
				out["amount"] += flt(r.discount_amount)
		return out


class RuleMatcher:
	"""The Pricing Rules ERPNext applies to a line, worked out in memory.

	POS Awesome applies a rule's discount without recording the rule on the line. Asking
	ERPNext line by line (get_pricing_rule_for_item) is exact but slow on big sites: for
	every line it runs three searches and reloads the whole rule, item list included
	(7,500 items on a Visuro rule). Here the active rules, their item / group / brand rows
	for the items of the period, and the group trees are read once, and each line goes
	through the same steps as ERPNext's utils.get_pricing_rules / filter_pricing_rules:

	* search by item code (or the item's template), then by item group (the item's group
	  or any parent), then by brand, stopping at the first step that finds a rule (the
	  isoft "Item Group and Brand" kind counts in the item group step, when its brand
	  matches too);
	* keep rules for this company, customer, customer group / territory (or a parent),
	  warehouse (or a parent), price list and posting date, with no supplier, campaign
	  or sales partner;
	* keep those whose min / max qty and amount fit, then the highest priority, then
	  (several percentage rules) the one for this price list.

	Where ERPNext would refuse to choose (two rules left), the one giving the line's own
	discount is taken. Rules are judged as they are now: one disabled or edited since the
	invoice is judged by its current settings. Rules that apply on other items, mixed
	conditions and cumulative rules are matched on the line alone."""

	ISOFT_KIND = "Item Group and Brand"

	def __init__(self, lines):
		self.cache = {}
		self.rules = {r.name: r for r in frappe.db.sql(
			"select * from `tabPricing Rule` where disable = 0 and selling = 1", as_dict=True)}
		if not self.rules or not lines:
			return
		names = list(self.rules)
		items = sorted({ln.item_code for ln in lines if ln.item_code})
		self.items = {}
		for chunk in chunks(items, 500):
			for it in frappe.db.sql("""select name, item_group, brand, variant_of from `tabItem`
					where name in %(items)s""", {"items": chunk}, as_dict=True):
				self.items[it.name] = it
		codes = sorted(set(items) | {it.variant_of for it in self.items.values() if it.variant_of})

		self.by_code = defaultdict(list)
		for chunk in chunks(codes, 500):
			for row in frappe.db.sql("""select parent, item_code, uom from `tabPricing Rule Item Code`
					where item_code in %(codes)s and parent in %(rules)s""",
					{"codes": chunk, "rules": names}, as_dict=True):
				self.by_code[row.item_code].append(row)
		self.by_group = defaultdict(list)
		for row in frappe.db.sql("""select parent, item_group, uom from `tabPricing Rule Item Group`
				where parent in %(rules)s""", {"rules": names}, as_dict=True):
			self.by_group[row.item_group].append(row)
		self.by_brand = defaultdict(list)
		self.rule_brands = defaultdict(set)
		for row in frappe.db.sql("""select parent, brand from `tabPricing Rule Brand`
				where parent in %(rules)s""", {"rules": names}, as_dict=True):
			self.by_brand[row.brand].append(row)
			self.rule_brands[row.parent].add(row.brand)

		customers = sorted({ln.customer for ln in lines if ln.customer})
		self.customers = {}
		for chunk in chunks(customers, 500):
			for c in frappe.db.sql("""select name, customer_group, territory from `tabCustomer`
					where name in %(c)s""", {"c": chunk}, as_dict=True):
				self.customers[c.name] = c
		self.trees = {}

	def ancestors(self, doctype, name):
		"""name and every group above it (as ERPNext's _get_tree_conditions)."""
		if not name:
			return set()
		tree = self.trees.get(doctype)
		if tree is None:
			tree = self.trees[doctype] = {r[0]: (r[1], r[2]) for r in frappe.db.sql(
				"select name, lft, rgt from `tab{0}`".format(doctype))}
		if name not in tree:
			return {name}
		lft, rgt = tree[name]
		return {n for n, (l, r) in tree.items() if l <= lft and r >= rgt}

	def match(self, ln):
		"""Names of the Pricing Rules ERPNext applies to this line; [] when none."""
		if not self.rules or ln.item_code not in getattr(self, "items", {}):
			return []
		key = (ln.item_code, ln.customer, ln.price_list, str(ln.posting_date), flt(ln.qty), ln.uom,
			ln.company, ln.warehouse, ln.currency, flt(ln.price_list_rate), flt(ln.discount_percentage))
		if key not in self.cache:
			self.cache[key] = self._match(ln)
		return self.cache[key]

	def _match(self, ln):
		item = self.items[ln.item_code]
		customer = self.customers.get(ln.customer) or frappe._dict()
		ctx = frappe._dict(
			date=getdate(ln.posting_date), company=ln.company, customer=ln.customer, price_list=ln.price_list,
			customer_groups=self.ancestors("Customer Group", customer.customer_group),
			territories=self.ancestors("Territory", customer.territory),
			warehouses=self.ancestors("Warehouse", ln.warehouse) if ln.warehouse else None,
		)
		found = []
		# 1. item code (or its template); the uom must fit unless the row is the template's
		rows = [r for r in self.by_code.get(ln.item_code, []) if not r.uom or r.uom == ln.uom]
		if item.variant_of:
			rows += self.by_code.get(item.variant_of, [])
		found += self.candidates(rows, ctx)
		# 2. item group (the item's group or a parent); the isoft kind needs its brand too
		if not found or self.multiple(found):
			rows = []
			for group in self.ancestors("Item Group", item.item_group):
				rows += [r for r in self.by_group.get(group, []) if not r.uom or r.uom == ln.uom]
			rows = [r for r in rows if self.rules[r.parent].apply_on != self.ISOFT_KIND
				or item.brand in self.rule_brands.get(r.parent, ())]
			found += self.candidates(rows, ctx)
		# 3. brand (not the isoft kind: it was judged with the item groups)
		if (not found or self.multiple(found)) and item.brand:
			rows = [r for r in self.by_brand.get(item.brand, [])
				if self.rules[r.parent].apply_on != self.ISOFT_KIND]
			found += self.candidates(rows, ctx)
		if not found:
			return []
		if self.multiple(found):
			return [r.name for r in self.fit_qty(found, ln)]
		chosen = self.choose(found, ln)
		return [chosen.name] if chosen else []

	def candidates(self, rows, ctx):
		out, seen = [], set()
		for row in rows:
			rule = self.rules.get(row.parent)
			if not rule or rule.name in seen or not self.applies(rule, ctx):
				continue
			seen.add(rule.name)
			out.append(frappe._dict(rule, uom=row.get("uom"), item_code=row.get("item_code")))
		return out

	def applies(self, rule, ctx):
		if rule.coupon_code_based or rule.apply_rule_on_other:
			return False
		if (rule.company or "") not in ("", ctx.company):
			return False
		if (rule.customer or "") not in ("", ctx.customer):
			return False
		if rule.get("supplier") or rule.get("supplier_group") or rule.get("campaign") or rule.get("sales_partner"):
			return False
		if rule.customer_group and rule.customer_group not in ctx.customer_groups:
			return False
		if rule.territory and rule.territory not in ctx.territories:
			return False
		if rule.warehouse and ctx.warehouses is not None and rule.warehouse not in ctx.warehouses:
			return False
		if (rule.for_price_list or "") not in ("", ctx.price_list):
			return False
		if not (getdate(rule.valid_from or "2000-01-01") <= ctx.date <= getdate(rule.valid_upto or "2500-12-31")):
			return False
		return True

	@staticmethod
	def multiple(rules):
		return any(r.apply_multiple_pricing_rules for r in rules)

	def fit_qty(self, rules, ln):
		qty = flt(ln.stock_qty) or flt(ln.qty) * flt(ln.conversion_factor or 1)
		amount = flt(ln.price_list_rate) * flt(ln.qty)
		out = []
		for r in rules:
			cf = 1.0
			if r.uom and r.uom != ln.stock_uom:
				cf = flt(ln.conversion_factor) if r.uom == ln.uom else 1.0
			if qty < flt(r.min_qty) * cf or (flt(r.max_qty) and qty > flt(r.max_qty) * cf):
				continue
			if r.uom and r.uom == ln.uom:
				cf = 1.0
			if amount < flt(r.min_amt) * cf or (flt(r.max_amt) and amount > flt(r.max_amt) * cf):
				continue
			out.append(r)
		return out

	def choose(self, rules, ln):
		rules = self.fit_qty(rules, ln)
		if len(rules) > 1:
			rules = [r for r in rules if r.currency == ln.currency] or rules
		if rules:
			top = max(cint(r.priority) for r in rules)
			if top:
				rules = [r for r in rules if cint(r.priority) == top]
		if len(rules) > 1 and {r.rate_or_discount for r in rules} == {"Discount Percentage"}:
			rules = [r for r in rules if r.for_price_list == ln.price_list] or rules
		if len(rules) > 1:
			# ERPNext would refuse to choose; take the rule that gives the line's own discount
			same = [r for r in rules if r.rate_or_discount == "Discount Percentage"
				and abs(flt(r.discount_percentage) - flt(ln.discount_percentage)) < 0.01]
			rules = same or rules
		rules.sort(key=lambda r: (cint(r.priority), r.name), reverse=True)   # as ERPNext: priority, then name, descending
		return rules[0] if rules else None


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


# ---------------------------------------------------------------- columns and summary


def get_columns():
	cur = {"fieldtype": "Currency", "options": "currency"}
	pct = {"fieldtype": "Percent", "disable_total": 1}
	return [
		{"label": _("Invoice Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
		{"label": _("Invoice Number"), "fieldname": "invoice", "fieldtype": "Link", "options": "Sales Invoice", "width": 190},
		{"label": _("Article"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 120},
		{"label": _("Barcode"), "fieldname": "barcode", "fieldtype": "Data", "width": 130},
		{"label": _("Description"), "fieldname": "item_name", "fieldtype": "Data", "width": 220},
		{"label": _("Quantity"), "fieldname": "qty", "fieldtype": "Float", "width": 80, "disable_total": 1},
		dict(pct, label=_("Defined Discount %"), fieldname="defined_discount", width=105),
		dict(cur, label=_("Defined Price Rate"), fieldname="defined_rate", width=125, disable_total=1),
		dict(pct, label=_("Invoiced Discount %"), fieldname="invoiced_discount", width=105),
		dict(cur, label=_("Invoiced Price Rate"), fieldname="invoiced_rate", width=125, disable_total=1),
		dict(pct, label=_("Difference Discount %"), fieldname="difference_discount", width=110),
		dict(cur, label=_("Difference Amount"), fieldname="difference_amount", width=130),
		{"label": _("User"), "fieldname": "owner", "fieldtype": "Link", "options": "User", "width": 190},
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 130},
		{"label": _("Customer Name"), "fieldname": "customer_name", "fieldtype": "Data", "width": 180},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]


def get_summary(rows):
	return [
		{"label": _("Lines"), "value": len(rows), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Invoices"), "value": len({r.invoice for r in rows}), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Users"), "value": len({r.owner for r in rows}), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Total Difference"), "value": sum(flt(r.difference_amount) for r in rows),
			"datatype": "Currency", "indicator": "Red"},
	]


# ---------------------------------------------------------------- Excel in the agreed layout


@frappe.whitelist()
def download_excel(filters):
	if not frappe.get_doc("Report", REPORT).is_permitted():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	filters = frappe._dict(json.loads(filters) if isinstance(filters, str) else filters)
	validate(filters)
	rows = get_rows(filters)
	frappe.response["filename"] = "{0} {1} {2}.xlsx".format(_(REPORT), filters.from_date, filters.to_date)
	frappe.response["filecontent"] = build_excel(filters, rows).getvalue()
	frappe.response["type"] = "binary"


def build_excel(filters, rows):
	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Border, Font, Side
	from openpyxl.utils import get_column_letter

	date_fmt = frappe.db.get_single_value("System Settings", "date_format") or "yyyy-mm-dd"
	precision = cint(frappe.db.get_default("currency_precision")) or 2
	money = "#,##0." + "0" * precision if precision else "#,##0"
	wb = Workbook()
	ws = wb.active
	ws.title = _("Discounts")[:31]
	bold = Font(bold=True)
	thin = Side(style="thin", color="000000")
	blue = Side(style="thin", color="5B9BD5")
	box = Border(left=thin, right=thin, top=thin, bottom=thin)

	ws["A1"] = _("Branch name :")
	ws["A1"].font = Font(bold=True, size=12)
	ws["B1"] = filters.get("branch") or _("All")
	ws["A3"] = _("Report Date")
	ws["A3"].font = Font(bold=True, size=12)
	ws["B3"] = _("From :")
	ws["C3"] = getdate(filters.from_date)
	ws["B4"] = _("To :")
	ws["C4"] = getdate(filters.to_date)
	for c in ("C3", "C4"):
		ws[c].number_format = date_fmt
		ws[c].alignment = Alignment(horizontal="left")

	for first, label in ((7, _("Defined")), (9, _("Invoiced")), (11, _("Difference"))):
		ws.merge_cells(start_row=4, start_column=first, end_row=4, end_column=first + 1)
		cell = ws.cell(row=4, column=first, value=label)
		cell.alignment = Alignment(horizontal="center")
		for col in (first, first + 1):
			ws.cell(row=4, column=col).border = box

	headers = [_("Invoice Date"), _("Invoice number"), _("Article"), _("Barcode"), _("Description"), _("Quantity"),
		_("Discount %"), _("Price Rate"), _("Discount %"), _("Price Rate"), _("Discount %"), _("Amount"), _("User"), _("Customer")]
	for col, label in enumerate(headers, 1):
		cell = ws.cell(row=5, column=col, value=label)
		cell.font = bold
		cell.border = Border(bottom=blue)

	fields = ["posting_date", "invoice", "item_code", "barcode", "item_name", "qty",
		"defined_discount", "defined_rate", "invoiced_discount", "invoiced_rate",
		"difference_discount", "difference_amount", "owner", "customer_name"]
	r = 6
	for row in rows:
		for col, field in enumerate(fields, 1):
			value = row.get(field)
			if field.endswith("_discount"):
				value = flt(value) / 100
			cell = ws.cell(row=r, column=col, value=value)
			cell.border = Border(bottom=blue)
			if field == "posting_date":
				cell.number_format = date_fmt
				cell.alignment = Alignment(horizontal="left")
			elif field.endswith("_discount"):
				cell.number_format = "0%" if float(flt(row.get(field))).is_integer() else "0.00%"
			elif field.endswith("_rate") or field == "difference_amount":
				cell.number_format = money
		r += 1

	if rows:
		ws.cell(row=r, column=5, value=_("Total")).font = bold
		total = ws.cell(row=r, column=12, value="=SUM(L6:L{0})".format(r - 1))
		total.font = bold
		total.number_format = money

	for col, width in enumerate((13, 22, 14, 16, 40, 10, 11, 14, 11, 14, 11, 14, 28, 30), 1):
		ws.column_dimensions[get_column_letter(col)].width = width
	ws.freeze_panes = "A6"

	out = BytesIO()
	wb.save(out)
	return out
