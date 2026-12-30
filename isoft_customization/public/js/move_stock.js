// Move Stock window (Item > Stock Levels, Stock Summary): choose the unit too.
// The server side is move_stock.py.
$(document).on("app_ready", () => {
	if (!window.erpnext) return;
	frappe.provide("erpnext.stock");

	const with_uom = (original) =>
		function (item) {
			return isoft_customization.with_dialog(() => original.apply(this, arguments), {
				edit(fields) {
					const at = fields.findIndex((df) => df.fieldname === "qty");
					if (at < 0 || fields.some((df) => df.fieldname === "uom")) return;
					fields.splice(at, 0, {
						fieldname: "uom",
						label: __("UOM"),
						fieldtype: "Link",
						options: "UOM",
						reqd: 1,
						get_query: () => ({
							query: "isoft_customization.move_stock.item_uoms",
							filters: { item_code: item },
						}),
					});
				},
				made(dialog) {
					frappe.db.get_value("Item", item, "stock_uom").then((r) => {
						const uom = r && r.message && r.message.stock_uom;
						if (uom && dialog.fields_dict.uom && !dialog.get_value("uom")) dialog.set_value("uom", uom);
					});
				},
			});
		};

	// ERPNext loads this window's code later, when a page with stock levels opens.
	let current = erpnext.stock.move_item && with_uom(erpnext.stock.move_item);
	Object.defineProperty(erpnext.stock, "move_item", {
		configurable: true,
		enumerable: true,
		get: () => current,
		set: (original) => {
			current = with_uom(original);
		},
	});
});
