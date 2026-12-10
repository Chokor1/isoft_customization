"""HTTP wrapper for erpnext.stock.get_item_details.get_item_tax_map.

Registered through ``override_whitelisted_methods`` in hooks.py, so it only
changes calls that come in over HTTP. Python callers import the core function
directly and pass real booleans; they are not affected.

Why: the ERPNext fork's get_item_tax_map takes ``is_return`` and, when it is
truthy, maps each Item Tax Template row to its ``tax_return_account`` instead
of its ``tax_type`` (ITEC: 345211 -> 34542 on purchases, 34531 -> 34541 on
sales). The desk's ``item_tax_template`` trigger in transaction.js sends
``is_return: false`` as a plain value, and Frappe v13's request.js only
JSON-encodes objects and arrays, so the server receives the string "false".
A non-empty string is truthy in Python, so a normal invoice got the return
account and add_taxes_from_item_tax_template appended a stray 34542 (or 34541)
row. Frappe re-fires Link triggers even when the value does not change, so
simply touching the Item Tax Template cell was enough, which is why invoices
with many lines hit it most.

Real returns (debit/credit notes) still send true and keep the return account.
"""
from __future__ import unicode_literals

import frappe
from erpnext.stock.get_item_details import get_item_tax_map as _core_get_item_tax_map

_TRUE_STRINGS = ("1", "true", "yes")


def _to_bool(value):
	# The browser sends booleans as strings ("false"/"true"/"0"/"1").
	if isinstance(value, str):
		return value.strip().lower() in _TRUE_STRINGS
	return bool(value)


@frappe.whitelist()
def get_item_tax_map(company, item_tax_template, as_json=True, is_return=False):
	return _core_get_item_tax_map(
		company, item_tax_template, as_json=as_json, is_return=_to_bool(is_return)
	)
