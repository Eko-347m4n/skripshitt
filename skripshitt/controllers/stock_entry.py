# -*- coding: utf-8 -*-
# Copyright (c) 2026, Eko Aji Wicaksono and contributors
# For license information, please see license.txt

import time
import frappe
from skripshitt.controllers.audit_logger import record_fsm_audit


def auto_complete_material_request(doc, method=None):
	"""
	Otomatisasi Transisi FSM Tahap 4: Approved -> Completed
	Pemicu Kejadian (Hook): on_submit pada DocType Stock Entry
	
	Fungsi:
	Ketika dokumen Stock Entry (Material Issue) disubmit oleh Staf Gudang, sistem secara otomatis:
	1. Menelusuri seluruh item yang memiliki tautan material_request.
	2. Mengubah status alur kerja Material Request terkait dari 'Approved' menjadi 'Completed'.
	3. Mencatat stempel waktu penyelesaian transaksi ke dalam 'FSM Audit Log'.
	"""
	t_start = time.perf_counter()
	updated_mrs = set()

	for item in doc.items:
		if getattr(item, "material_request", None):
			mr_name = item.material_request
			if mr_name not in updated_mrs:
				frappe.db.set_value("Material Request", mr_name, "workflow_state", "Completed")
				updated_mrs.add(mr_name)
				
				latency_ms = (time.perf_counter() - t_start) * 1000.0
				record_fsm_audit(
					event_type="Auto Complete (Stock Entry Submit)",
					status="Success (Pass)",
					material_request=mr_name,
					workflow_state="Completed",
					latency_ms=latency_ms,
					message=f"Material Request '{mr_name}' otomatis berstatus Completed melalui Stock Entry '{doc.name}'.",
					commit=False,
				)
