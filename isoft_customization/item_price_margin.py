"""Cost and margin on selling Item Prices.

Cost is the average valuation of the stock on hand. Margin follows Margin Type:
- On Price List Rate: (price - cost) / price
- On Valuation Rate:  (price - cost) / cost
"""
import frappe


def _company_currency():
	company = frappe.defaults.get_defaults().get("company")
	return company and frappe.get_cached_value("Company", company, "default_currency")


@frappe.whitelist()
def get_cost(item_code, currency):
	frappe.has_permission("Item Price", throw=True)
	if currency != _company_currency():
		return None
	return frappe.db.sql(
		"""select sum(actual_qty * valuation_rate) / sum(actual_qty)
		from `tabBin` where actual_qty > 0 and item_code = %s""",
		item_code,
	)[0][0]


def update_all():
	"""Hourly. Skipped when the company does not work in the site's default currency."""
	if frappe.defaults.get_defaults().get("currency") != _company_currency():
		return

	frappe.db.sql(
		"""update `tabItem Price` price
		left join (
			select item_code, sum(actual_qty * valuation_rate) / sum(actual_qty) as cost
			from `tabBin` where actual_qty > 0 group by item_code
		) stock on stock.item_code = price.item_code
		set price.cost = ifnull(stock.cost, 0)
		where price.selling = 1"""
	)
	# "On Valuation Rate" was looked for under a name the form never saved, so it always got 0.
	frappe.db.sql(
		"""update `tabItem Price`
		set margin = round(
			if(ifnull(margin_type, '') in ('On Valuation Rate', 'On Cost'),
				(price_list_rate - cost) / cost,
				(price_list_rate - cost) / price_list_rate) * 100, 4)
		where selling = 1 and price_list_rate > 0 and cost > 0"""
	)
