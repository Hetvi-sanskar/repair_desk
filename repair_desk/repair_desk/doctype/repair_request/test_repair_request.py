# Copyright (c) 2026, Hetvi and Contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, now_datetime, today

from repair_desk.repair_desk.doctype.repair_request.repair_request import make_sales_invoice
from repair_desk.repair_desk.report.pending_repairs.pending_repairs import (
	execute as execute_pending_repairs,
)
from repair_desk.repair_desk.report.technician_performance.technician_performance import (
	execute as execute_technician_performance,
)
from repair_desk.tasks import send_sla_alerts

# On IntegrationTestCase, the doctype test records and all
# link-field test record dependencies are recursively loaded
# Use these module variables to add/remove to/from that list
EXTRA_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]
IGNORE_TEST_RECORD_DEPENDENCIES = ["Sales Invoice", "Customer", "Item", "Device Category", "Technician"]


class IntegrationTestRepairRequest(IntegrationTestCase):
	"""
	Integration tests for RepairRequest, validations, warranty, reports, feedback, and invoicing.
	"""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.exists("Device Category", "Test Warranty Phone"):
			frappe.get_doc({"doctype": "Device Category", "category_name": "Test Warranty Phone"}).insert(
				ignore_permissions=True
			)

	def _make_technician(self, name="Test Tech"):
		return frappe.get_doc(
			{
				"doctype": "Technician",
				"technician_name": name,
				"skill": "Test Warranty Phone",
				"is_active": 1,
			}
		).insert(ignore_permissions=True)

	def _ensure_non_stock_item(self, item_code):
		if frappe.db.exists("Item", item_code):
			return item_code
		item_group = frappe.db.get_value("Item Group", {"is_group": 0}, "name") or "All Item Groups"
		uom = frappe.db.get_value("UOM", {}, "name") or "Nos"
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": item_code,
				"item_name": item_code,
				"item_group": item_group,
				"stock_uom": uom,
				"is_stock_item": 0,
			}
		).insert(ignore_permissions=True)
		return item_code

	def _ensure_customer(self):
		existing = frappe.db.get_value("Customer", {}, "name")
		if existing:
			return existing
		customer_group = (
			frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "All Customer Groups"
		)
		territory = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "All Territories"
		return (
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": "_Test Repair Customer",
					"customer_group": customer_group,
					"territory": territory,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def _make_request(
		self,
		purchase_date=None,
		phone="9876543210",
		parts=None,
		technician=None,
		customer=None,
		status="Open",
	):
		return frappe.get_doc(
			{
				"doctype": "Repair Request",
				"customer_name": "Test Customer",
				"phone": phone,
				"customer": customer,
				"device_category": "Test Warranty Phone",
				"problem": "Screen cracked",
				"request_date": today(),
				"purchase_date": purchase_date,
				"technician": technician,
				"status": status,
				"parts": parts or [],
			}
		).insert()

	def test_recent_purchase_date_sets_zero_visit_charge(self):
		doc = self._make_request(purchase_date=add_months(today(), -2))
		self.assertEqual(doc.warranty_status, "In Warranty")
		self.assertEqual(doc.visit_charge, 0)
		self.assertEqual(doc.total_amount, 0)

	def test_old_purchase_date_sets_default_visit_charge(self):
		doc = self._make_request(purchase_date=add_months(today(), -24))
		self.assertEqual(doc.warranty_status, "Out of Warranty")
		self.assertEqual(doc.visit_charge, 200)
		self.assertEqual(doc.total_amount, 200)

	def test_future_purchase_date_raises_validation_error(self):
		with self.assertRaises(frappe.ValidationError):
			self._make_request(purchase_date=add_days(today(), 1))

	def test_invalid_phone_raises_validation_error(self):
		for bad_phone in ("1234567890", "98765", "abcdefghij"):
			with self.assertRaises(frappe.ValidationError):
				self._make_request(phone=bad_phone)

	def test_part_validations_and_amount_totals(self):
		item_code = self._ensure_non_stock_item("_Test Repair Part")

		with self.assertRaises(frappe.ValidationError):
			self._make_request(parts=[{"item": item_code, "qty": 0, "rate": 100}])

		with self.assertRaises(frappe.ValidationError):
			self._make_request(parts=[{"item": item_code, "qty": 1, "rate": -10}])

		doc = self._make_request(
			purchase_date=add_months(today(), -24),
			parts=[{"item": item_code, "qty": 2, "rate": 150}],
		)
		self.assertEqual(doc.parts[0].amount, 300)
		self.assertEqual(doc.visit_charge, 200)
		self.assertEqual(doc.total_amount, 500)

	def test_submit_requires_technician(self):
		doc = self._make_request(purchase_date=add_months(today(), -2))
		with self.assertRaises(frappe.ValidationError):
			doc.submit()

	def test_status_allow_on_submit(self):
		tech = self._make_technician("Test Tech SLA")
		doc = self._make_request(purchase_date=add_months(today(), -2), technician=tech.name)
		doc.submit()

		doc.status = "Completed"
		doc.save()
		self.assertEqual(frappe.db.get_value("Repair Request", doc.name, "status"), "Completed")

	def test_customer_feedback_allowed_only_when_completed(self):
		tech = self._make_technician("Test Tech Feedback")
		doc = self._make_request(purchase_date=add_months(today(), -2), technician=tech.name)

		doc.customer_rating = 0.8
		with self.assertRaises(frappe.ValidationError):
			doc.save()

		doc.reload()
		doc.submit()

		doc.customer_feedback = "Should fail before Completed"
		with self.assertRaises(frappe.ValidationError):
			doc.save()

		doc.reload()
		doc.status = "Completed"
		doc.customer_rating = 1.0
		doc.customer_feedback = "Quick and clean repair"
		doc.save()

		self.assertEqual(frappe.db.get_value("Repair Request", doc.name, "customer_rating"), 1.0)
		self.assertEqual(
			frappe.db.get_value("Repair Request", doc.name, "customer_feedback"),
			"Quick and clean repair",
		)

	def test_send_sla_alerts_marks_overdue_and_skips_completed(self):
		settings = frappe.get_single("Repair Desk Settings")
		settings.alert_email = "alerts@example.com"
		settings.save(ignore_permissions=True)

		overdue = self._make_request(purchase_date=add_months(today(), -2))
		overdue.db_set("sla_date", add_days(now_datetime(), -1), update_modified=False)

		completed = self._make_request(purchase_date=add_months(today(), -2))
		completed.db_set("sla_date", add_days(now_datetime(), -1), update_modified=False)
		completed.db_set("status", "Completed", update_modified=False)

		not_due = self._make_request(purchase_date=add_months(today(), -2))
		not_due.db_set("sla_date", add_days(now_datetime(), 1), update_modified=False)

		with patch("frappe.sendmail") as mock_sendmail:
			alerted = send_sla_alerts()

		self.assertIn(overdue.name, alerted)
		self.assertNotIn(completed.name, alerted)
		self.assertNotIn(not_due.name, alerted)
		self.assertEqual(mock_sendmail.call_count, len(alerted))
		self.assertTrue(
			any(call.kwargs.get("reference_name") == overdue.name for call in mock_sendmail.call_args_list)
		)
		self.assertEqual(frappe.db.get_value("Repair Request", overdue.name, "sla_alert_sent"), 1)
		self.assertEqual(frappe.db.get_value("Repair Request", completed.name, "sla_alert_sent"), 0)

		with patch("frappe.sendmail") as mock_sendmail_again:
			alerted_again = send_sla_alerts()
		self.assertEqual(alerted_again, [])
		mock_sendmail_again.assert_not_called()

	def test_pending_repairs_and_technician_performance_reports(self):
		tech = self._make_technician("Report Tech")

		pending_late = self._make_request(
			purchase_date=add_months(today(), -2),
			technician=tech.name,
			status="Assigned",
		)
		pending_late.db_set("sla_date", add_days(now_datetime(), -1), update_modified=False)

		pending_ok = self._make_request(
			purchase_date=add_months(today(), -2),
			technician=tech.name,
			status="In Progress",
		)
		pending_ok.db_set("sla_date", add_days(now_datetime(), 1), update_modified=False)

		done_req = self._make_request(
			purchase_date=add_months(today(), -2),
			technician=tech.name,
			status="Completed",
		)

		_, rows, _, chart = execute_pending_repairs({"technician": tech.name})
		row_map = {r["name"]: r for r in rows}
		self.assertIn(pending_late.name, row_map)
		self.assertIn(pending_ok.name, row_map)
		self.assertNotIn(done_req.name, row_map)
		self.assertEqual(row_map[pending_late.name]["is_late"], 1)
		self.assertEqual(row_map[pending_ok.name]["is_late"], 0)
		self.assertEqual(chart["type"], "bar")

		_, late_only, _, _ = execute_pending_repairs({"technician": tech.name, "only_late": 1})
		self.assertEqual([r["name"] for r in late_only], [pending_late.name])

		_, perf_rows, _, _ = execute_technician_performance({"device_category": "Test Warranty Phone"})
		perf = next(r for r in perf_rows if r["technician"] == tech.name)
		self.assertEqual(perf["assigned_count"], 3)
		self.assertEqual(perf["completed_count"], 1)
		self.assertEqual(perf["pending_count"], 2)
		self.assertEqual(perf["late_count"], 1)

	def test_make_sales_invoice_creation_and_guards(self):
		tech = self._make_technician("Invoice Tech")
		customer = self._ensure_customer()
		part_item = self._ensure_non_stock_item("_Test Repair Part")
		self._ensure_non_stock_item("Visit Charge")

		if not frappe.defaults.get_global_default("default_company"):
			company = frappe.db.get_value("Company", {}, "name")
			if company:
				frappe.db.set_default("company", company)

		draft_doc = self._make_request(purchase_date=add_months(today(), -24), technician=tech.name)
		with self.assertRaises(frappe.ValidationError):
			make_sales_invoice(draft_doc.name)

		no_cust_doc = self._make_request(purchase_date=add_months(today(), -24), technician=tech.name)
		no_cust_doc.submit()
		with self.assertRaises(frappe.ValidationError):
			make_sales_invoice(no_cust_doc.name)

		req = self._make_request(
			purchase_date=add_months(today(), -24),
			technician=tech.name,
			customer=customer,
			parts=[{"item": part_item, "qty": 2, "rate": 150}],
		)
		req.submit()

		invoice_name = make_sales_invoice(req.name)
		self.assertTrue(frappe.db.exists("Sales Invoice", invoice_name))
		self.assertEqual(frappe.db.get_value("Repair Request", req.name, "sales_invoice"), invoice_name)

		inv = frappe.get_doc("Sales Invoice", invoice_name)
		self.assertEqual(
			[(i.item_code, i.qty, i.rate) for i in inv.items],
			[(part_item, 2.0, 150.0), ("Visit Charge", 1.0, 200.0)],
		)

		with self.assertRaises(frappe.ValidationError):
			make_sales_invoice(req.name)
