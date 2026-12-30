"""LIFO beside FIFO and Moving Average, on Item and Stock Settings.

ERPNext keeps stock in layers for every method but Moving Average, and takes them out
oldest first. For a LIFO item they are taken out newest first. Everything around that
(balances, values, repost) is ERPNext's own code.
"""
import json

from frappe.utils import flt

from isoft_customization.patching import wrap
from isoft_customization.stock_queue import StockQueue, totals


def _get_fifo_values(original, self, sle):
	if self.valuation_method != "LIFO":
		return original(self, sle)

	queue = StockQueue(self.wh_data.stock_queue, last_in_first_out=True)
	qty, incoming_rate, outgoing_rate = flt(sle.actual_qty), flt(sle.incoming_rate), flt(sle.outgoing_rate)
	if qty > 0:
		queue.add(qty, incoming_rate)
	else:
		queue.remove(abs(qty), outgoing_rate, lambda: missing_rate(self, sle))

	balance, value = queue.totals()
	if balance:
		self.wh_data.valuation_rate = value / balance
	if not queue.layers:
		queue.layers.append([0, sle.incoming_rate or sle.outgoing_rate or self.wh_data.valuation_rate])
	self.wh_data.stock_queue = queue.layers


def missing_rate(entries, sle):
	if entries.check_if_allow_zero_valuation_rate(sle.voucher_type, sle.voucher_detail_no):
		return 0.0
	return entries.get_fallback_rate(sle)


def _get_incoming_rate(original, args, raise_error_if_no_rate=True):
	from erpnext.stock.stock_ledger import get_previous_sle
	from erpnext.stock.utils import get_valuation_method

	if isinstance(args, str):
		args = json.loads(args)

	if not (args.get("serial_no") or "").strip() and get_valuation_method(args.get("item_code")) == "LIFO":
		layers = json.loads((get_previous_sle(args) or {}).get("stock_queue") or "[]")
		if layers:
			qty = flt(args.get("qty"))
			if qty < 0:
				layers = StockQueue(layers, last_in_first_out=True).remove(abs(qty))
			balance, value = totals(layers)
			if balance and value:
				return flt(value / balance)
	return original(args, raise_error_if_no_rate)


def apply(*args, **kwargs):
	from erpnext.stock import utils
	from erpnext.stock.stock_ledger import update_entries_after

	wrap(update_entries_after, "get_fifo_values", _get_fifo_values)
	wrap(utils, "get_incoming_rate", _get_incoming_rate)
