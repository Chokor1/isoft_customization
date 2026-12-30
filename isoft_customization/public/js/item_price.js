// Cost and margin on a selling Item Price. The hourly job uses the same formulas:
// see item_price_margin.py.
(() => {
	const on_cost = (frm) => frm.doc.margin_type !== "On Price List Rate";

	function fetch_cost(frm) {
		if (!frm.doc.item_code || !frm.doc.selling) return;
		frappe.xcall("isoft_customization.item_price_margin.get_cost", {
			item_code: frm.doc.item_code,
			currency: frm.doc.currency,
		}).then((cost) => frm.set_value("cost", cost || 0)).then(() => show_margin(frm));
	}

	function show_margin(frm) {
		const { selling, price_list_rate: rate, cost } = frm.doc;
		if (!selling || !rate || !cost) return;
		frm.doc.margin = flt(((rate - cost) / (on_cost(frm) ? cost : rate)) * 100, 4);
		frm.refresh_field("margin");
	}

	function set_rate(frm) {
		const { selling, margin, cost } = frm.doc;
		if (!selling || !margin || !cost) return;
		if (!on_cost(frm) && margin >= 100) {
			frappe.show_alert({ message: __("A margin on the price must be below 100%"), indicator: "orange" });
			return;
		}
		const rate = on_cost(frm) ? cost * (1 + margin / 100) : cost / (1 - margin / 100);
		frm.doc.price_list_rate = flt(rate, precision("price_list_rate", frm.doc));
		frm.refresh_field("price_list_rate");
	}

	frappe.ui.form.on("Item Price", {
		refresh: show_margin,
		selling: fetch_cost,
		item_code: fetch_cost,
		price_list_rate: show_margin,
		margin: set_rate,
		margin_type: set_rate,
	});
})();
