import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, add_to_date, flt, getdate, now_datetime, today


class RepairRequest(Document):
    def validate(self):
        self.validate_phone()
        self.set_defaults_from_settings()
        self.apply_warranty()
        self.calculate_amounts()

    def before_submit(self):
        if not self.technician:
            frappe.throw(_("Submit se pehle Technician assign karo."))

    def validate_phone(self):
        if not re.fullmatch(r"[6-9]\d{9}", (self.phone or "").strip()):
            frappe.throw(_("10 digit ka sahi mobile number daalo."))

    def set_defaults_from_settings(self):
        settings = frappe.get_cached_doc("Repair Desk Settings")
        if self.is_new():
            self.visit_charge = settings.visit_charge
        if not self.sla_date:
            self.sla_date = add_to_date(now_datetime(), hours=settings.sla_hours)

    def apply_warranty(self):
        settings = frappe.get_cached_doc("Repair Desk Settings")
        request_date = getdate(self.request_date or today())

        if self.purchase_date and getdate(self.purchase_date) > request_date:
            frappe.throw(_("Purchase Date, Request Date ke baad nahi ho sakti."))

        in_warranty = bool(self.purchase_date) and request_date <= getdate(
            add_months(self.purchase_date, settings.warranty_months)
        )
        self.warranty_status = "In Warranty" if in_warranty else "Out of Warranty"
        self.visit_charge = 0 if in_warranty else settings.visit_charge

    def calculate_amounts(self):
        parts_total = 0
        for row in self.parts:
            if flt(row.qty) <= 0:
                frappe.throw(_("Row {0}: Qty 0 se zyada honi chahiye.").format(row.idx))
            if flt(row.rate) < 0:
                frappe.throw(_("Row {0}: Rate negative nahi ho sakta.").format(row.idx))
            row.amount = flt(row.qty) * flt(row.rate)
            parts_total += row.amount
        self.total_amount = parts_total + flt(self.visit_charge)


@frappe.whitelist()
def suggest_technician(device_category: str):
    frappe.has_permission("Repair Request", "write", throw=True)

    technicians = frappe.get_all(
        "Technician",
        filters={"skill": device_category, "is_active": 1},
        pluck="name",
    )
    if not technicians:
        frappe.throw(_("Is category ke liye koi active technician nahi hai."))

    def pending_count(technician):
        return frappe.db.count(
            "Repair Request",
            {"technician": technician, "status": ["!=", "Completed"], "docstatus": ["<", 2]},
        )

    return min(technicians, key=pending_count)


@frappe.whitelist(methods=["POST"])
def make_sales_invoice(source_name: str):
    doc = frappe.get_doc("Repair Request", source_name, for_update=True)
    doc.check_permission("read")
    frappe.has_permission("Sales Invoice", "create", throw=True)

    if doc.docstatus != 1:
        frappe.throw(_("Pehle Repair Request Submit karo."))
    if not doc.customer:
        frappe.throw(_("Invoice ke liye Customer zaruri hai."))
    if doc.sales_invoice:
        frappe.throw(_("Invoice pehle se bana hai: {0}").format(doc.sales_invoice))

    items = [{"item_code": p.item, "qty": p.qty, "rate": p.rate} for p in doc.parts]
    if doc.visit_charge:
        items.append({"item_code": "Visit Charge", "qty": 1, "rate": doc.visit_charge})

    invoice = frappe.get_doc(
        {"doctype": "Sales Invoice", "customer": doc.customer, "ignore_pricing_rule": 1, "items": items}
    )
    invoice.insert()
    doc.db_set("sales_invoice", invoice.name)
    return invoice.name