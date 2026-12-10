# Copyright (c) 2026, Eko Aji Wicaksono and contributors
# For license information, please see license.txt

import time

import frappe


def record_fsm_audit(
	event_type: str,
	status: str,
	material_request: str | None = None,
	workflow_state: str | None = None,
	item_code: str | None = None,
	requested_qty: float = 0.0,
	warehouse: str | None = None,
	actual_qty: float = 0.0,
	latency_ms: float = 0.0,
	message: str = "",
	commit: bool = False,
):
	"""
	Mencatat jejak audit komputasi FSM secara persisten ke dalam DocType 'FSM Audit Log'.
	Jika commit=True, log langsung di-commit agar tetap tersimpan meskipun transaksi utama
	mengalami SQL Rollback akibat frappe.throw.
	"""
	try:
		user = frappe.session.user or "Administrator"
		log = frappe.get_doc(
			{
				"doctype": "FSM Audit Log",
				"event_type": event_type,
				"status": status,
				"material_request": material_request,
				"workflow_state": workflow_state,
				"user": user,
				"item_code": item_code,
				"requested_qty": requested_qty,
				"warehouse": warehouse,
				"actual_qty": actual_qty,
				"latency_ms": round(latency_ms, 2),
				"message": message,
			}
		)
		log.insert(ignore_permissions=True)
		if commit:
			# ponytail: frappe v16 warns on explicit commit in before_validate/before_submit to protect atomicity; gracefully ignored if blocked by framework
			try:
				frappe.db.commit()
			except Exception:
				pass
		return log
	except Exception as exc:
		frappe.logger("skripshitt").error(f"Gagal mencatat FSM Audit Log: {exc}")
		return None
