# Copyright (c) 2026, Eko Aji Wicaksono and contributors
# For license information, please see license.txt

import time

import frappe
from frappe import _

from skripshitt.controllers.audit_logger import record_fsm_audit


def validate_fsm(doc, method=None):
	"""
	Lapis 2 Dual-Layer Integrity Gate: FSM Transition Gate
	Pemicu Kejadian (Hook): before_validate pada DocType Material Request

	Fungsi:
	1. Memvalidasi nilai batas bawah kuantitas Rk > 0 (Boundary Value Analysis sisi peladen).
	2. Mengintersepsi aksi transisi saat dokumen beralih ke 'Pending Approval' atau 'Approved'.
	3. Mengevaluasi Guard Condition matematis: V(Ik, Rk) = 1 jika Rk <= Ik, dan V(Ik, Rk) = 0 jika Rk > Ik.
	4. Memicu pembatalan atomik (SQL Rollback) via frappe.throw jika terdeteksi defisit stok pada tabel tabBin.
	"""
	t_start = time.perf_counter()

	# 1. Validasi Batas Bawah (BVA): Kuantitas wajib integer positif
	for item in doc.items:
		if item.qty is None or item.qty <= 0:
			latency_ms = (time.perf_counter() - t_start) * 1000.0
			msg = f"Kuantitas permintaan (Rk) wajib bernilai integer positif (> 0)! Ditemukan qty={item.qty} pada '{item.item_code}'."
			record_fsm_audit(
				event_type="Transition Gate (Before Validate)",
				status="Failed (Rollback)",
				material_request=doc.name,
				workflow_state=doc.workflow_state or "Draft",
				item_code=item.item_code,
				requested_qty=item.qty or 0.0,
				warehouse=item.warehouse,
				latency_ms=latency_ms,
				message=msg,
				commit=True,
			)
			frappe.throw(msg, title=_("Peringatan Validasi Input"))

	# 2. Evaluasi Guard Condition FSM pada State Transisi
	if doc.workflow_state in ("Pending Approval", "Approved"):
		first_actual_qty = 0.0
		for idx, item in enumerate(doc.items):
			wh = item.warehouse or "Stores - PTX"
			stok_aktual = frappe.db.get_value(
				"Bin",
				{"item_code": item.item_code, "warehouse": wh},
				"actual_qty",
			) or 0.0
			if idx == 0:
				first_actual_qty = stok_aktual

			jumlah_diminta = item.qty

			if jumlah_diminta > stok_aktual:
				latency_ms = (time.perf_counter() - t_start) * 1000.0
				msg = (
					f"Error Validasi FSM [V(Ik, Rk) = 0]: Kuantitas permintaan ({jumlah_diminta} {item.uom}) "
					f"melebihi ketersediaan stok fisik aktual ({stok_aktual} {item.uom}) untuk suku cadang "
					f"'{item.item_code}' pada gudang '{wh}'. Transaksi dibatalkan (SQL Rollback) "
					f"dan dokumen tetap berstatus Draft. Silakan revisi kuantitas pengajuan <= {stok_aktual}."
				)
				record_fsm_audit(
					event_type="Transition Gate (Before Validate)",
					status="Failed (Rollback)",
					material_request=doc.name,
					workflow_state=doc.workflow_state,
					item_code=item.item_code,
					requested_qty=jumlah_diminta,
					warehouse=wh,
					actual_qty=stok_aktual,
					latency_ms=latency_ms,
					message=msg,
					commit=True,
				)
				frappe.throw(msg, title=_("Validasi Ketersediaan Stok Gagal (FSM Gate)"))

		# Seluruh item lolos validasi FSM
		latency_ms = (time.perf_counter() - t_start) * 1000.0
		first_item = doc.items[0] if doc.items else None
		record_fsm_audit(
			event_type="Transition Gate (Before Validate)",
			status="Success (Pass)",
			material_request=doc.name,
			workflow_state=doc.workflow_state,
			item_code=first_item.item_code if first_item else None,
			requested_qty=first_item.qty if first_item else 0.0,
			warehouse=first_item.warehouse if first_item else None,
			actual_qty=first_actual_qty if first_item else 0.0,
			latency_ms=latency_ms,
			message="Validasi FSM Berhasil: V(Ik, Rk) = 1. Seluruh suku cadang mencukupi di gudang.",
			commit=False,
		)


def before_submit_fsm(doc, method=None):
	"""
	Lapis 2 Final Security Gate: Otorisasi RBAC & Validasi Final Sebelum Submit
	Pemicu Kejadian (Hook): before_submit pada DocType Material Request

	Fungsi:
	1. Python Security Guard: Memblokir direct submission oleh pengguna non-Manager (RBAC enforcement di peladen).
	2. Pengecekan ulang ketersediaan stok fisik MariaDB sebelum dokumen resmi terkunci (docstatus = 1).
	"""
	t_start = time.perf_counter()
	user = frappe.session.user
	user_roles = frappe.get_roles(user)

	# 1. Python Security Guard: Penolakan Otorisasi Ilegal
	if "Operational Manager" not in user_roles and "System Manager" not in user_roles:
		latency_ms = (time.perf_counter() - t_start) * 1000.0
		msg = (
			f"Akses Otorisasi Ditolak [RBAC Security Enforcement]: Pengguna '{user}' dengan peran {user_roles} "
			f"tidak memiliki wewenang untuk menyetujui atau men-submit Material Request. "
			f"Hanya pengguna dengan peran 'Operational Manager' yang diizinkan."
		)
		record_fsm_audit(
			event_type="Direct Submit Attempt",
			status="Blocked (Unauthorized)",
			material_request=doc.name,
			workflow_state=doc.workflow_state,
			latency_ms=latency_ms,
			message=msg,
			commit=True,
		)
		frappe.throw(msg, frappe.PermissionError, title=_("Pelanggaran Otorisasi RBAC"))

	# 2. Validasi Kuantitas & Stok Final
	for item in doc.items:
		if not item.qty or item.qty <= 0:
			frappe.throw(
				f"Kuantitas permintaan (Rk) untuk item '{item.item_code}' wajib bernilai integer positif (> 0)!",
				title=_("Peringatan Validasi Input")
			)

		wh = item.warehouse or "Stores - PTX"
		stok_aktual = frappe.db.get_value(
			"Bin",
			{"item_code": item.item_code, "warehouse": wh},
			"actual_qty",
		) or 0.0

		jumlah_diminta = item.qty

		if jumlah_diminta > stok_aktual:
			latency_ms = (time.perf_counter() - t_start) * 1000.0
			msg = (
				f"Error Validasi FSM [V(Ik, Rk) = 0]: Kuantitas permintaan ({jumlah_diminta} {item.uom}) "
				f"melebihi ketersediaan stok fisik aktual ({stok_aktual} {item.uom}) untuk suku cadang "
				f"'{item.item_code}' pada gudang '{wh}'. Transaksi dibatalkan (SQL Rollback)."
			)
			record_fsm_audit(
				event_type="Final Gate (Before Submit)",
				status="Failed (Rollback)",
				material_request=doc.name,
				workflow_state=doc.workflow_state,
				item_code=item.item_code,
				requested_qty=jumlah_diminta,
				warehouse=wh,
				actual_qty=stok_aktual,
				latency_ms=latency_ms,
				message=msg,
				commit=True,
			)
			frappe.throw(msg, title=_("Validasi Ketersediaan Stok Gagal (FSM Gate)"))

	# Log persetujuan final sukses
	latency_ms = (time.perf_counter() - t_start) * 1000.0
	record_fsm_audit(
		event_type="Final Gate (Before Submit)",
		status="Success (Pass)",
		material_request=doc.name,
		workflow_state=doc.workflow_state or "Approved",
		latency_ms=latency_ms,
		message="Material Request berhasil disetujui oleh Manajer Operasional.",
		commit=False,
	)
