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