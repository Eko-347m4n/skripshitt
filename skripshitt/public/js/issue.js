// =============================================================================
// Integrasi Antarmuka Tahap 1 (Issue) -> Tahap 2 (Material Request)
// App    : skripshitt (Maintenance Inventory Integration)
// DocType: Issue
// =============================================================================
frappe.ui.form.on("Issue", {
    refresh: function(frm) {
        if (!frm.is_new() && frm.doc.status !== "Closed") {
            frm.add_custom_button(__("Buat Material Request"), function() {
                frappe.new_doc("Material Request", {
                    material_request_type: "Material Issue",
                    custom_issue_link: frm.doc.name
                });
            }, __("Actions"));
        }
    }
});
