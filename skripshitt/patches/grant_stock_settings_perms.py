import frappe
from frappe.permissions import add_permission, update_permission_property


def execute():
	"""Berikan izin read pada Stock Settings untuk Stock User dan peran pemeliharaan."""
	for role in ("Stock User", "Maintenance User", "Operational Manager"):
		add_permission("Stock Settings", role, permlevel=0, ptype="read")
		update_permission_property("Stock Settings", role, 0, "read", 1)

	frappe.clear_cache(doctype="Stock Settings")
