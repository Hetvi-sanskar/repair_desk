import frappe
from frappe import _
from frappe.utils import now_datetime


def send_sla_alerts():
	"""Send email alerts for overdue non-completed Repair Requests and mark sla_alert_sent."""
	settings = frappe.get_cached_doc("Repair Desk Settings")
	if not settings.alert_email:
		return []

	overdue_requests = frappe.get_all(
		"Repair Request",
		filters={
			"docstatus": ["<", 2],
			"status": ["!=", "Completed"],
			"sla_alert_sent": 0,
			"sla_date": ["<", now_datetime()],
		},
		fields=["name", "customer_name", "status", "sla_date", "technician"],
	)

	alerted = []
	for req in overdue_requests:
		if not req.sla_date:
			continue

		frappe.sendmail(
			recipients=[settings.alert_email],
			subject=_("SLA Alert: Repair Request {0} is overdue").format(req.name),
			message=_(
				"Repair Request {0} for {1} (Status: {2}, Technician: {3}) breached SLA at {4}."
			).format(
				req.name,
				req.customer_name,
				req.status,
				req.technician or _("Unassigned"),
				req.sla_date,
			),
			reference_doctype="Repair Request",
			reference_name=req.name,
		)
		frappe.db.set_value("Repair Request", req.name, "sla_alert_sent", 1, update_modified=False)
		alerted.append(req.name)

	return alerted
