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
			"fieldname": "technician",
			"label": _("Technician"),
			"fieldtype": "Link",
			"options": "Technician",
			"width": 140,
		},
		{
			"fieldname": "technician_name",
			"label": _("Technician Name"),
			"fieldtype": "Data",
			"width": 160,
		},
		{
			"fieldname": "skill",
			"label": _("Skill"),
			"fieldtype": "Link",
			"options": "Device Category",
			"width": 130,
		},
		{
			"fieldname": "assigned_count",
			"label": _("Assigned"),
			"fieldtype": "Int",
			"width": 100,
		},
		{
			"fieldname": "completed_count",
			"label": _("Completed"),
			"fieldtype": "Int",
			"width": 110,
		},
		{
			"fieldname": "pending_count",
			"label": _("Pending"),
			"fieldtype": "Int",
			"width": 100,
		},
		{
			"fieldname": "late_count",
			"label": _("Late"),
			"fieldtype": "Int",
			"width": 90,
		},
	]


def get_data(filters):
	tech_filters = {}
	if filters.get("device_category"):
		tech_filters["skill"] = filters.device_category

	technicians = frappe.get_all(
		"Technician",
		filters=tech_filters,
		fields=["name", "technician_name", "skill"],
		order_by="technician_name asc",
	)
	if not technicians:
		return []

	req_filters = {
		"docstatus": ["<", 2],
		"technician": ["is", "set"],
	}
	if filters.get("from_date") and filters.get("to_date"):
		req_filters["request_date"] = ["between", [filters.from_date, filters.to_date]]
	elif filters.get("from_date"):
		req_filters["request_date"] = [">=", filters.from_date]
	elif filters.get("to_date"):
		req_filters["request_date"] = ["<=", filters.to_date]

	requests = frappe.get_all(
		"Repair Request",
		filters=req_filters,
		fields=["technician", "status", "sla_date"],
	)

	stats = {
		t.name: {
			"technician": t.name,
			"technician_name": t.technician_name,
			"skill": t.skill,
			"assigned_count": 0,
			"completed_count": 0,
			"pending_count": 0,
			"late_count": 0,
		}
		for t in technicians
	}

	now = now_datetime()
	for req in requests:
		row = stats.get(req.technician)
		if not row:
			continue
		row["assigned_count"] += 1
		if req.status == "Completed":
			row["completed_count"] += 1
		else:
			row["pending_count"] += 1
			if req.sla_date and get_datetime(req.sla_date) < now:
				row["late_count"] += 1

	return list(stats.values())


def get_chart(data):
	return {
		"data": {
			"labels": [row["technician_name"] for row in data],
			"datasets": [
				{"name": _("Completed"), "values": [row["completed_count"] for row in data]},
				{"name": _("Pending"), "values": [row["pending_count"] for row in data]},
				{"name": _("Late"), "values": [row["late_count"] for row in data]},
			],
		},
		"type": "bar",
		"colors": ["#28a745", "#ffc107", "#dc3545"],
	}
