frappe.ui.form.on("Repair Request", {
    refresh(frm) {
        if (frm.doc.docstatus !== 1 || frm.doc.sales_invoice) return;

        frm.add_custom_button(__("Create Invoice"), () => {
            frappe.call({
                method: "repair_desk.repair_desk.doctype.repair_request.repair_request.make_sales_invoice",
                args: { source_name: frm.doc.name },
                freeze: true,
                callback(r) {
                    if (r.message) frappe.set_route("Form", "Sales Invoice", r.message);
                },
            });
        });
    },
});