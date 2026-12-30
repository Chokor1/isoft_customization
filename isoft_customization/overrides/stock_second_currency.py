"""Stock value kept in a second currency too (Stock Settings > Stock Ledger Setting).

While ERPNext works out the stock layers in company currency, a second set of layers is
kept in the other currency, at the rate of each purchase. Both are saved on the Stock
Ledger Entry: foreign_stock_queue and foreign_valuation_rate. ERPNext's own values are not
touched, and with the switch off nothing here runs.

The rate is the one of the document when it is in that currency; otherwise the latest
Currency Exchange record; otherwise the Backup Exchange Rate. Moving Average items have no
layers, so their second value stays 0.
"""
import json

import frappe
from frappe import _
from frappe.utils import cint, flt

from isoft_customization.overrides.stock_lifo import missing_rate
from isoft_customization.patching import wrap
from isoft_customization.stock_queue import StockQueue, totals

DOCUMENTS_WITH_RATE = ("Purchase Invoice", "Sales Invoice", "Purchase Receipt", "Delivery Note")


class SecondCurrency:
	"""Exchange rates for one repost, so each is read only once."""

	def __init__(self, company):
		settings = frappe.get_cached_doc("Stock Settings")
		self.enabled = bool(cint(settings.get("enable_foreign_currency")))
		if not self.enabled:
			return
		self.currency = settings.get("foreign_currency")
		self.backup_rate = flt(settings.get("backup_exchange_rate"))
		self.company_currency = frappe.get_cached_value("Company", company, "default_currency")
		self.precision = cint(frappe.db.get_default("float_precision")) or 2
		self.document_rates = {}
		self._latest_rate = None

	def convert(self, sle, amount):
		return flt(flt(amount) / self.rate(sle), self.precision)

	def rate(self, sle):
		return self._document_rate(sle) or self.latest_rate

	def _document_rate(self, sle):
		if sle.voucher_type not in DOCUMENTS_WITH_RATE:
			return None
		key = (sle.voucher_type, sle.voucher_no)
		if key not in self.document_rates:
			currency, rate = frappe.db.get_value(*key, ["currency", "conversion_rate"]) or (None, None)
			self.document_rates[key] = (flt(rate) or 1) if currency == self.currency else None
		return self.document_rates[key]

	@property
	def latest_rate(self):
		if self._latest_rate is None:
			latest = frappe.get_all(
				"Currency Exchange",
				filters={"from_currency": self.currency, "to_currency": self.company_currency},
				pluck="exchange_rate", order_by="creation desc", limit=1,
			)
			rate = flt(latest[0]) if latest else 0
			self._latest_rate = rate if rate > 0 else (self.backup_rate if self.backup_rate > 0 else 1)
		return self._latest_rate


def _initialize_previous_data(original, self, args):
	original(self, args)
	if not hasattr(self, "second_currency"):
		self.second_currency = SecondCurrency(self.company)
	if self.second_currency.enabled:
		data = self.data[args.warehouse]
		data.foreign_stock_queue = json.loads(data.previous_sle.get("foreign_stock_queue") or "[]")


def _process_sle(original, self, sle):
	if not self.second_currency.enabled:
		return original(self, sle)

	refused = _count(self.exceptions)
	original(self, sle)
	if _count(self.exceptions) > refused:
		return  # not enough stock: ERPNext did not value this entry either

	data = self.data[sle.warehouse]
	_update_layers(self, sle, data)

	balance, value = totals(data.foreign_stock_queue)
	sle.foreign_valuation_rate = round(value / balance, 2) if balance else 0
	sle.foreign_stock_queue = json.dumps(data.foreign_stock_queue)
	frappe.db.set_value(
		"Stock Ledger Entry",
		sle.name,
		{"foreign_valuation_rate": sle.foreign_valuation_rate, "foreign_stock_queue": sle.foreign_stock_queue},
		update_modified=False,
	)


def _update_layers(self, sle, data):
	from erpnext.stock.doctype.serial_no.serial_no import get_serial_nos

	if self.valuation_method == "Moving Average" or get_serial_nos(sle.serial_no):
		return

	def convert(rate):
		return self.second_currency.convert(sle, rate)

	if sle.voucher_type == "Stock Reconciliation" and not sle.batch_no:
		data.foreign_stock_queue = [[data.qty_after_transaction, convert(data.valuation_rate)]]
		return

	queue = StockQueue(data.foreign_stock_queue, last_in_first_out=self.valuation_method == "LIFO")
	qty = flt(sle.actual_qty)
	if qty > 0:
		queue.add(qty, convert(sle.incoming_rate))
	else:
		queue.remove(abs(qty), convert(sle.outgoing_rate), lambda: convert(missing_rate(self, sle)))
	if not queue.layers:
		queue.layers.append([0, convert(sle.incoming_rate or sle.outgoing_rate or data.valuation_rate)])
	data.foreign_stock_queue = queue.layers


def _count(exceptions):
	return sum(len(rows) for rows in exceptions.values())


def validate_settings(doc, method=None):
	"""Stock Settings: the switch is fixed once there is stock, and needs a rate."""
	before = cint(frappe.db.get_single_value("Stock Settings", "enable_foreign_currency"))
	if cint(doc.enable_foreign_currency) != before and frappe.db.exists("Stock Ledger Entry", {}):
		frappe.throw(_("Cannot enable or disable Foreign Currency while Stock Ledger Entries exist."))
	if cint(doc.enable_foreign_currency) and flt(doc.backup_exchange_rate) <= 0:
		frappe.throw(_("Backup Exchange Rate must be greater than 0 when Foreign Currency is enabled."))


def apply(*args, **kwargs):
	from erpnext.stock.stock_ledger import update_entries_after

	wrap(update_entries_after, "initialize_previous_data", _initialize_previous_data)
	wrap(update_entries_after, "process_sle", _process_sle)
