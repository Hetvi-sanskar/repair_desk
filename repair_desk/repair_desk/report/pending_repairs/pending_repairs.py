import frappe
from frappe import _
from frappe.utils import get_datetime, now_datetime


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = get_columns()
	data = get_data(filters)
	chart = get_chart(data)
	return columns, data, None, chart


def get_columns():
	return [
		{
			"fieldname": "name",
			"label": _("Repair Request"),
			"fieldtype": "Link",
			"options": "Repair Request",
			"width": 150,
		},
		{
			"fieldname": "customer_name",
			"label": _("Customer Name"),
			"fieldtype": "Data",
			"width": 160,
		},
		{
			"fieldname": "device_category",
			"label": _("Device Category"),
			"fieldtype": "Link",
			"options": "Device Category",
			"width": 140,
		},
		{
			"fieldname": "technician",
			"label": _("Technician"),
			"fieldtype": "Link",
			"options": "Technician",
			"width": 140,
		},
		{
			"fieldname": "status",
			"label": _("Status"),
			"fieldtype": "Data",
			"width": 120,
		},
		{
			"fieldname": "request_date",
			"label": _("Request Date"),
			"fieldtype": "Date",
			"width": 110,
		},
		{
			"fieldname": "sla_date",
			"label": _("SLA Date"),
			"fieldtype": "Datetime",
			"width": 160,
		},
		{
			"fieldname": "is_late",
			"label": _("Late"),
			"fieldtype": "Check",
			"width": 90,
		},
	]


def get_data(filters):
	query_filters = {
		"docstatus": ["<", 2],
		"status": ["!=", "Completed"],
	}
	if filters.get("technician"):
		query_filters["technician"] = filters.technician
	if filters.get("status"):
		query_filters["status"] = filters.status

	rows = frappe.get_all(
		"Repair Request",
		filters=query_filters,
		fields=[
			"name",
			"customer_name",
			"device_category",
			"technician",
			"status",
			"request_date",
			"sla_date",
		],
		order_by="sla_date asc",
	)

	now = now_datetime()
	result = []
	for row in rows:
		is_late = 1 if (row.sla_date and get_datetime(row.sla_date) < now) else 0
		if filters.get("only_late") and not is_late:
			continue
		row["is_late"] = is_late
		result.append(row)

	return result


def get_chart(data):
	statuses = ["Open", "Assigned", "In Progress"]
	on_time_counts = []
	late_counts = []
	for status in statuses:
		matching = [row for row in data if row.get("status") == status]
		late = sum(1 for row in matching if row.get("is_late"))
		on_time_counts.append(len(matching) - late)
		late_counts.append(late)

	return {
		"data": {
			"labels": statuses,
			"datasets": [
				{"name": _("On Time"), "values": on_time_counts},
				{"name": _("Late"), "values": late_counts},
			],
		},
		"type": "bar",
		"colors": ["#28a745", "#dc3545"],
	}
