import frappe
from frappe.permissions import add_permission, update_permission_property


def execute():
	"""Berikan izin read/select pada Support Settings dan Asset untuk peran pemeliharaan."""
	for role in ("Maintenance User", "Support Team", "Operational Manager", "Stock User"):
		add_permission("Support Settings", role, permlevel=0, ptype="read")
		update_permission_property("Support Settings", role, 0, "read", 1)

	for role in ("Maintenance User", "Support Team", "Operational Manager"):
		add_permission("Asset", role, permlevel=0, ptype="read")
		update_permission_property("Asset", role, 0, "read", 1)
		update_permission_property("Asset", role, 0, "select", 1)

	frappe.clear_cache(doctype="Support Settings")
	frappe.clear_cache(doctype="Asset")
