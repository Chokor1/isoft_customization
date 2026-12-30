"""Data Import accepts files the way people type them.

* spaces around a value are dropped;
* e-mail addresses are read in lower case;
* a link matches whatever its letter case, and takes the spelling of the record.
"""
import frappe
from frappe.utils import cstr

from isoft_customization.patching import wrap


def _link_exists(original, self, value, df):
	"""The name as stored, or False."""
	# Per import. Frappe's own list lives as long as the server process, so a record added
	# after a failed import was still reported as missing.
	found = frappe.local.flags.setdefault("isoft_import_links", {})
	value = cstr(value)
	key = "{0}::{1}".format(df.options, value.lower())
	if found.get(key) is None:
		stored = frappe.db.exists(df.options, value)
		if not stored:
			# Only matters where the database tells upper from lower case.
			row = frappe.db.sql(
				"select name from `tab{0}` where lower(name) = %s limit 1".format(df.options), value.lower()
			)
			stored = row[0][0] if row else False
		# Single DocTypes answer True.
		found[key] = value if stored is True else stored
	return found[key]


def _validate_value(original, self, value, col):
	result = original(self, value, col)
	if col.df.fieldtype == "Link" and result:
		return self.link_exists(result, col.df) or result
	return result


def _parse_value(original, self, value, col):
	if isinstance(value, str):
		value = value.strip()
		if col.df.fieldtype == "Data" and (col.df.options or "").strip() == "Email":
			value = value.lower()
	return original(self, value, col)


def apply(*args, **kwargs):
	from frappe.core.doctype.data_import.importer import Row

	wrap(Row, "link_exists", _link_exists)
	wrap(Row, "validate_value", _validate_value)
	wrap(Row, "parse_value", _parse_value)
