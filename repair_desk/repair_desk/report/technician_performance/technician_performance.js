frappe.query_reports["Technician Performance"] = {
	filters: [
		{
			fieldname: "device_category",
			label: __("Device Category"),
			fieldtype: "Link",
			options: "Device Category",
		},
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
		},
	],
};
