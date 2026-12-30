// A payment term with a discount date but no discount is not a discount. ERPNext then asked
// for the date of an early payment discount that does not exist.
$(document).on("app_ready", () => {
	const proto = window.erpnext && erpnext.TransactionController && erpnext.TransactionController.prototype;
	if (!proto || !proto.has_discount_in_schedule || proto._isoft_schedule_discount) return;
	proto._isoft_schedule_discount = true;

	const original = proto.has_discount_in_schedule;
	proto.has_discount_in_schedule = function () {
		return (
			original.apply(this, arguments) &&
			this.frm.doc.payment_schedule.some((row) => row.discount_date && row.discount)
		);
	};
});
