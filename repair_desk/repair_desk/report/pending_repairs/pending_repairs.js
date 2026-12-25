frappe.query_reports["Pending Repairs"] = {
	filters: [
		{
			fieldname: "technician",
			label: __("Technician"),
			fieldtype: "Link",
			options: "Technician",
		},
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: "\nOpen\nAssigned\nIn Progress",
		},
		{
			fieldname: "only_late",
			label: __("Late Only"),
			fieldtype: "Check",
		},
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "is_late" && data) {
			if (data.is_late) {
				return `<span class="indicator-pill red">${__("Late")}</span>`;
			}
			return `<span class="indicator-pill green">${__("On Time")}</span>`;
		}
		return value;
	},
};
