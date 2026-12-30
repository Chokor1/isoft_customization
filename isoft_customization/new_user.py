"""First password of a new user. Replaces the fixed "DefaultPass" core used to give everyone.

- An administrator typed a password, or the welcome email goes out: nothing to add.
- Otherwise (most sites have no outgoing email) the user gets a random temporary
  password, shown once to whoever saved the form and stored only as a hash.

Either way the user must choose a new one at first login, when System Settings
"Force User to Reset Password" is on.
"""
import secrets

import frappe
from frappe import _
from frappe.utils import cint
from frappe.utils.password import update_password

# No 0/O, 1/l/I: the password is read from a screen and typed by hand.
ALPHABET = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
LENGTH = 12

# Only a person saving a form can read the message. Code that creates users (shop
# sign-up, imports, integrations) sets its own password or leaves none.
FORM_METHODS = (
	"frappe.desk.form.save.savedocs",
	"frappe.client.save",
	"frappe.client.insert",
	"frappe.contacts.doctype.contact.contact.invite_user",
)


def after_insert(doc, method=None):
	if doc.name in frappe.STANDARD_USERS or frappe.flags.in_install:
		return

	# An expired date makes the login page ask for a new password.
	frappe.db.set_value("User", doc.name, "last_password_reset_date", "1970-01-01", update_modified=False)

	if doc.get("_User__new_password") or _welcome_email_goes_out(doc) or not _saved_from_a_form():
		return

	password = "".join(secrets.choice(ALPHABET) for _i in range(LENGTH))
	update_password(doc.name, password)
	frappe.msgprint(
		_("Temporary password for {0}: {1}").format(
			frappe.bold(frappe.utils.escape_html(doc.name)), "<code>{0}</code>".format(password)
		)
		+ "<br><br>"
		+ _("Give it to the user now. It is not shown again."),
		title=_("Temporary Password"),
	)


def _welcome_email_goes_out(doc):
	if doc.flags.no_welcome_mail or not cint(doc.send_welcome_email):
		return False
	return bool(
		frappe.conf.get("mail_server")
		or frappe.db.exists("Email Account", {"enable_outgoing": 1, "default_outgoing": 1})
	)


def _saved_from_a_form():
	if not getattr(frappe.local, "request", None) or frappe.session.user == "Guest":
		return False
	return frappe.local.form_dict.get("cmd") in FORM_METHODS
