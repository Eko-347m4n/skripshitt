// =============================================================================
// Lapis 1 Dual-Layer Integrity Gate: Validasi Batas Bawah (Boundary Value)
// App    : skripshitt (Maintenance Inventory Integration)
// DocType: Material Request (Child Table: Material Request Item)
// =============================================================================
frappe.ui.form.on("Material Request Item", {
    qty: function(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        if (row.qty <= 0) {
            frappe.msgprint({
                title: __("Peringatan Validasi Input"),
                indicator: "orange",
                message: __("Kuantitas permintaan (Rk) wajib bernilai integer positif (> 0)!")
            });
            frappe.model.set_value(cdt, cdn, "qty", 1);
        }
    }
});
