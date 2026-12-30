"""Item variants: attributes in the user's language, and none left out.

* The Create Variant window sends the attribute names and values as shown, so in
  Portuguese they are translated back before ERPNext looks them up.
* A new variant needs every attribute of its template, with a value of that attribute.
  Different letter case is corrected.
"""
import json

import frappe
from frappe import _
from frappe.utils import cstr

from isoft_customization.patching import wrap


def as_stored(template, args):
	"""`args` with attribute names and values as they are in the database."""
	if isinstance(args, str):
		args = json.loads(args)
	if not args:
		return args

	names, values = {}, {}
	for row in template.attributes:
		names[_(row.attribute)] = names[row.attribute] = row.attribute
		for value in _values(row.attribute):
			values[_(value)] = values[value] = value
	return {
		names.get(name, name): values.get(value, value) if isinstance(value, str) else value
		for name, value in args.items()
	}


def _values(attribute):
	return frappe.get_all("Item Attribute Value", filters={"parent": attribute}, pluck="attribute_value")


def _find_variant(original, template, args, variant_item_code=None):
	doc = frappe.get_doc("Item", template) if isinstance(template, str) else template
	return original(template, as_stored(doc, args), variant_item_code)


def _create_variant(original, item, args):
	return original(item, as_stored(frappe.get_doc("Item", item), args))


def _validate_item_variant_attributes(original, item, args=None):
	if args:
		doc = frappe.get_doc("Item", item) if isinstance(item, str) else item
		args = as_stored(frappe.get_doc("Item", doc.variant_of) if doc.variant_of else doc, args)
	return original(item, args)


def validate_item(doc, method=None):
	if not doc.variant_of or not doc.is_new():
		return
	template = frappe.get_doc("Item", doc.variant_of)
	if not template.attributes:
		return

	expected = {row.attribute: _values(row.attribute) for row in template.attributes}
	filled = {row.attribute for row in doc.attributes if row.attribute_value}
	problems = []

	missing = [name for name in expected if name not in filled]
	if missing:
		problems.append(_("Missing attributes: {0}").format(", ".join(missing)))

	for row in doc.attributes:
		valid = expected.get(row.attribute)
		value = cstr(row.attribute_value)
		# No list means a numeric attribute, which ERPNext checks by its range.
		if not value or not valid or value in valid:
			continue
		stored = next((v for v in valid if v.lower() == value.lower()), None)
		if stored:
			row.attribute_value = stored
		else:
			problems.append(
				_("{0}: '{1}' is not one of {2}").format(row.attribute, value, ", ".join(valid))
			)

	extra = {row.attribute for row in doc.attributes} - set(expected)
	if extra:
		problems.append(_("Attributes the template does not have: {0}").format(", ".join(sorted(extra))))

	if problems:
		frappe.throw(
			"<br>".join(frappe.utils.escape_html(p) for p in problems),
			title=_("Variant Attribute Structure Error"),
			is_minimizable=True,
		)


def apply(*args, **kwargs):
	from erpnext.controllers import item_variant

	wrap(item_variant, "find_variant", _find_variant)
	wrap(item_variant, "create_variant", _create_variant)
	wrap(item_variant, "validate_item_variant_attributes", _validate_item_variant_attributes)
