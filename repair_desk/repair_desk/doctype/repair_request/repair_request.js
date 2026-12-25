frappe.ui.form.on("Repair Request", {
    setup(frm) {
        frm.set_query("technician", () => ({
            filters: { is_active: 1, skill: frm.doc.device_category },
        }));
    },

    refresh(frm) {
        if (frm.doc.docstatus === 0) {
            frm.add_custom_button(__("Add Part"), () => open_part_dialog(frm));
        }
    },

    device_category(frm) {
        frm.set_value("technician", "");
    },

    technician(frm) {
        if (frm.doc.technician && frm.doc.status === "Open") {
            frm.set_value("status", "Assigned");
        }
    },
});

frappe.ui.form.on("Repair Part", {
    qty: update_row,
    rate: update_row,
    parts_remove: update_total,
});

function update_row(frm, cdt, cdn) {
    const row = locals[cdt][cdn];
    frappe.model.set_value(cdt, cdn, "amount", flt(row.qty) * flt(row.rate));
    update_total(frm);
}

function update_total(frm) {
    const parts = (frm.doc.parts || []).reduce((sum, row) => sum + flt(row.amount), 0);
    frm.set_value("total_amount", parts + flt(frm.doc.visit_charge));
}

function open_part_dialog(frm) {
    const dialog = new frappe.ui.Dialog({
        title: __("Add Part"),
        fields: [
            { fieldname: "item", label: __("Item"), fieldtype: "Link", options: "Item", reqd: 1 },
            { fieldname: "qty", label: __("Qty"), fieldtype: "Float", default: 1, reqd: 1 },
            { fieldname: "rate", label: __("Rate"), fieldtype: "Currency", reqd: 1 },
        ],
        primary_action_label: __("Add"),
        primary_action(values) {
            if (values.qty <= 0 || values.rate < 0) {
                frappe.msgprint(__("Qty 0 se zyada aur Rate 0 ya zyada hona chahiye."));
                return;
            }
            frm.add_child("parts", { ...values, amount: values.qty * values.rate });
            frm.refresh_field("parts");
            update_total(frm);
            dialog.hide();
        },
    });
    dialog.show();
}   
frappe.ui.form.on("Repair Request", {
    refresh(frm) {
        if (frm.doc.docstatus !== 0) return;

        frm.add_custom_button(__("Assign Technician"), () => {
            if (!frm.doc.device_category) {
                frappe.msgprint(__("Pehle Device Category chuno."));
                return;
            }
            frappe.call({
                method: "repair_desk.repair_desk.doctype.repair_request.repair_request.suggest_technician",
                args: { device_category: frm.doc.device_category },
                callback(r) {
                    if (r.message) frm.set_value("technician", r.message);
                },
            });
        });
    },
});frappe.ui.form.on("Repair Request", { refresh(frm) { if (frm.doc.docstatus !== 1 || frm.doc.sales_invoice) return; frm.add_custom_button(__("Create Invoice"), () => { frappe.call({ method: "repair_desk.repair_desk.doctype.repair_request.repair_request.make_sales_invoice", args: { source_name: frm.doc.name }, freeze: true, callback(r) { if (r.message) frappe.set_route("Form", "Sales Invoice", r.message); } }); }); } });

frappe.ui.form.on("Repair Request", {
    refresh(frm) {
        toggle_feedback_fields(frm);
    },
    status(frm) {
        toggle_feedback_fields(frm);
    },
});

function toggle_feedback_fields(frm) {
    const can_give_feedback = frm.doc.status === "Completed";
    frm.set_df_property("customer_rating", "read_only", can_give_feedback ? 0 : 1);
    frm.set_df_property("customer_feedback", "read_only", can_give_feedback ? 0 : 1);
}
