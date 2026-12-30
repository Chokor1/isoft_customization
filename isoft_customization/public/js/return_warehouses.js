// Credit notes and delivery note returns: offer only the warehouses allowed for the
// company (Stock Settings > Allowed Return Warehouses). See return_warehouses.py.
$(document).on("app_ready", () => {
	const queries = window.erpnext && erpnext.queries;
	if (!queries || !queries.warehouse || queries.warehouse.isoft_returns) return;

	const original = queries.warehouse;
	queries.warehouse = function (doc) {
		const query = original.call(this, doc);
		if (
			frappe.boot.force_warehouse_selection_on_returns &&
			doc && doc.is_return && ["Sales Invoice", "Delivery Note"].includes(doc.doctype)
		) {
			const allowed = (frappe.boot.allowed_return_warehouses || {})[doc.company];
			if (allowed && allowed.length) query.filters.push(["Warehouse", "name", "in", allowed]);
		}
		return query;
	};
	queries.warehouse.isoft_returns = true;
});
