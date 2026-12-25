# Copyright (c) 2026, Hetvi and Contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, now_datetime, today

from repair_desk.tasks import send_sla_alerts

# On IntegrationTestCase, the doctype test records and all
# link-field test record dependencies are recursively loaded
# Use these module variables to add/remove to/from that list
EXTRA_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]
IGNORE_TEST_RECORD_DEPENDENCIES = ["Sales Invoice", "Customer", "Item", "Device Category", "Technician"]


class IntegrationTestRepairRequest(IntegrationTestCase):
	"""
	Integration tests for RepairRequest.
	Use this class for testing interactions between multiple components.
	"""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.exists("Device Category", "Test Warranty Phone"):
			frappe.get_doc({"doctype": "Device Category", "category_name": "Test Warranty Phone"}).insert(
				ignore_permissions=True
			)

	def _make_request(self, purchase_date=None):
		return frappe.get_doc(
			{
				"doctype": "Repair Request",
				"customer_name": "Test Customer",
				"phone": "9876543210",
				"device_category": "Test Warranty Phone",
				"problem": "Screen cracked",
				"request_date": today(),
				"purchase_date": purchase_date,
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

	def test_status_allow_on_submit(self):
		tech = frappe.get_doc(
			{
				"doctype": "Technician",
				"technician_name": "Test Tech SLA",
				"skill": "Test Warranty Phone",
				"is_active": 1,
			}
		).insert(ignore_permissions=True)

		doc = self._make_request(purchase_date=add_months(today(), -2))
		doc.technician = tech.name
		doc.save()
		doc.submit()

		doc.status = "Completed"
		doc.save()
		self.assertEqual(frappe.db.get_value("Repair Request", doc.name, "status"), "Completed")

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
		self.assertEqual(mock_sendmail.call_count, 1)
		self.assertEqual(frappe.db.get_value("Repair Request", overdue.name, "sla_alert_sent"), 1)
		self.assertEqual(frappe.db.get_value("Repair Request", completed.name, "sla_alert_sent"), 0)

		with patch("frappe.sendmail") as mock_sendmail_again:
			alerted_again = send_sla_alerts()
		self.assertEqual(alerted_again, [])
		mock_sendmail_again.assert_not_called()
