"""Stock in layers of [quantity, rate]: first in first out, or last in first out."""
from frappe.utils import flt

QTY, RATE = 0, 1


def near_zero(number, precision=7):
	return 0.0 if abs(flt(number)) < 1.0 / (10**precision) else flt(number)


class StockQueue:
	def __init__(self, layers=None, last_in_first_out=False):
		self.layers = layers if layers is not None else []
		self.lifo = last_in_first_out

	def totals(self):
		"""(quantity, value)"""
		return totals(self.layers)

	def add(self, qty, rate):
		if not self.layers:
			self.layers.append([0, 0])

		last = self.layers[-1]
		if last[RATE] == rate:
			last[QTY] += qty
		elif last[QTY] > 0:
			self.layers.append([qty, rate])
		else:
			# Below zero: the new stock first covers what was already sent out.
			balance = last[QTY] + qty
			if balance > 0:
				self.layers[-1] = [balance, rate]
			else:
				last[QTY] = balance

	def remove(self, qty, outgoing_rate=0.0, missing_rate=None):
		"""Take `qty` out and return the layers taken. `missing_rate()` prices stock that is not there."""
		taken = []
		while qty:
			if not self.layers:
				self.layers.append([0, missing_rate() if missing_rate else 0.0])

			index = self._next(outgoing_rate)
			layer = self.layers[index]
			if qty >= layer[QTY]:
				qty = near_zero(qty - layer[QTY])
				taken.append(self.layers.pop(index))
				if not self.layers and qty:
					rate = outgoing_rate or layer[RATE]
					self.layers.append([-qty, rate])
					taken.append([qty, rate])
					break
			else:
				layer[QTY] = near_zero(layer[QTY] - qty)
				taken.append([qty, layer[RATE]])
				qty = 0
		return taken

	def _next(self, outgoing_rate):
		if self.lifo:
			return -1
		if outgoing_rate > 0:
			for index, layer in enumerate(self.layers):
				if layer[RATE] == outgoing_rate:
					return index
		return 0


def totals(layers):
	return (
		near_zero(sum(flt(layer[QTY]) for layer in layers)),
		near_zero(sum(flt(layer[QTY]) * flt(layer[RATE]) for layer in layers)),
	)
