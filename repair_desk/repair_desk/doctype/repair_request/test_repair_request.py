# Copyright (c) 2026, Hetvi and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, today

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
