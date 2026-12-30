// Colours for the two statuses ISOFT adds to the Quotation list.
(function () {
	const settings = frappe.listview_settings["Quotation"] || (frappe.listview_settings["Quotation"] = {});
	const original = settings.get_indicator;
	const ours = { "Partially Invoiced": "blue", Invoiced: "purple" };

	settings.get_indicator = function (doc) {
		if (ours[doc.status]) return [__(doc.status), ours[doc.status], "status,=," + doc.status];
		return original && original.call(this, doc);
	};
})();
