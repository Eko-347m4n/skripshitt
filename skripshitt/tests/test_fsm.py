# Copyright (c) 2026, Eko Aji Wicaksono and contributors
# For license information, please see license.txt

import frappe
from erpnext.stock.doctype.material_request.material_request import make_stock_entry
from frappe.model.workflow import (
	WorkflowPermissionError,
	WorkflowTransitionError,
	apply_workflow,
	get_transitions,
)
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate


class TestFSMIntegration(FrappeTestCase):
	"""
	Unit test suite untuk memverifikasi logika kontrol FSM, atomisitas ACID,
	dan penegakan RBAC pada aplikasi 'skripshitt'.
	"""

	def setUp(self):
		frappe.set_user("Administrator")
		# Reset saldo item uji di Stores - PTX
		targets = {
			"SPAREPART-TEST-01": 50.0,
			"SPAREPART-TEST-02": 10.0,
			"SPAREPART-TEST-03": 15.0,
			"SPAREPART-TEST-04": 30.0,
		}
		for code, target_qty in targets.items():
			cur_qty = (
				frappe.db.get_value("Bin", {"item_code": code, "warehouse": "Stores - PTX"}, "actual_qty")
				or 0.0
			)
			diff = target_qty - float(cur_qty)
			if diff > 0:
				se = frappe.get_doc(
					{
						"doctype": "Stock Entry",
						"stock_entry_type": "Material Receipt",
						"purpose": "Material Receipt",
						"company": "PT X",
						"items": [
							{
								"item_code": code,
								"t_warehouse": "Stores - PTX",
								"qty": diff,
								"uom": "Unit",
								"stock_uom": "Unit",
								"conversion_factor": 1,
								"basic_rate": 100000,
							}
						],
					}
				)
				se.insert(ignore_permissions=True)
				se.submit()

	def test_01_positive_cycle(self):
		"""TC-POS-01: Verifikasi transisi normal 4 tahap (Rk=5 <= Ik=50)"""
		frappe.set_user("teknisi1@ptx.local")
		issue = frappe.get_doc(
			{
				"doctype": "Issue",
				"subject": "Test Issue Spindle Unit",
				"status": "Open",
				"custom_asset_id": "MSN-PROD-CNC-01",
			}
		).insert()

		frappe.set_user("ka_teknisi@ptx.local")
		mr = frappe.get_doc(
			{
				"doctype": "Material Request",
				"material_request_type": "Material Issue",
				"company": "PT X",
				"transaction_date": nowdate(),
				"schedule_date": nowdate(),
				"custom_issue_link": issue.name,
				"set_warehouse": "Stores - PTX",
				"items": [
					{
						"item_code": "SPAREPART-TEST-01",
						"warehouse": "Stores - PTX",
						"qty": 5,
						"uom": "Unit",
						"schedule_date": nowdate(),
					}
				],
			}
		).insert()

		apply_workflow(mr, "Submit for Approval")
		assert mr.name is not None
		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "workflow_state"), "Pending Approval")

		frappe.set_user("manager@ptx.local")
		mr_app = frappe.get_doc("Material Request", mr.name)
		apply_workflow(mr_app, "Approve")
		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "docstatus"), 1)

		frappe.set_user("stafgudang@ptx.local")
		se = frappe.get_doc(make_stock_entry(mr.name))
		se.insert()
		se.submit()

		mr_final = frappe.get_doc("Material Request", mr.name)
		self.assertEqual(mr_final.get("workflow_state"), "Completed")

	def test_02_negative_single_deficit(self):
		"""TC-NEG-01: Verifikasi intersepsi defisit stok tunggal (Rk=100 > Ik=15)"""
		frappe.set_user("ka_teknisi@ptx.local")
		mr = frappe.get_doc(
			{
				"doctype": "Material Request",
				"material_request_type": "Material Issue",
				"company": "PT X",
				"transaction_date": nowdate(),
				"schedule_date": nowdate(),
				"set_warehouse": "Stores - PTX",
				"items": [
					{
						"item_code": "SPAREPART-TEST-03",
						"warehouse": "Stores - PTX",
						"qty": 100,
						"uom": "Unit",
						"schedule_date": nowdate(),
					}
				],
			}
		).insert()

		with self.assertRaises(frappe.ValidationError):
			apply_workflow(mr, "Submit for Approval")

		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "workflow_state"), "Draft")
		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "docstatus"), 0)

	def test_03_negative_lower_boundary_bva(self):
		"""TC-NEG-02: Verifikasi penolakan batas bawah BVA (Rk=0 & Rk=-3)"""
		frappe.set_user("ka_teknisi@ptx.local")
		for invalid_qty in (0, -3):
			with self.assertRaises(frappe.ValidationError):
				frappe.get_doc(
					{
						"doctype": "Material Request",
						"material_request_type": "Material Issue",
						"company": "PT X",
						"transaction_date": nowdate(),
						"schedule_date": nowdate(),
						"items": [
							{
								"item_code": "SPAREPART-TEST-01",
								"warehouse": "Stores - PTX",
								"qty": invalid_qty,
								"uom": "Unit",
								"schedule_date": nowdate(),
							}
						],
					}
				).insert()

	def test_04_negative_rbac_illegal_submission(self):
		"""TC-NEG-03: Verifikasi penolakan otorisasi ilegal oleh Maintenance User & Stock User"""
		frappe.set_user("ka_teknisi@ptx.local")
		mr = frappe.get_doc(
			{
				"doctype": "Material Request",
				"material_request_type": "Material Issue",
				"company": "PT X",
				"transaction_date": nowdate(),
				"schedule_date": nowdate(),
				"set_warehouse": "Stores - PTX",
				"items": [
					{
						"item_code": "SPAREPART-TEST-04",
						"warehouse": "Stores - PTX",
						"qty": 3,
						"uom": "Unit",
						"schedule_date": nowdate(),
					}
				],
			}
		).insert()
		apply_workflow(mr, "Submit for Approval")

		for unauthorized_user in ("teknisi1@ptx.local", "stafgudang@ptx.local"):
			frappe.set_user(unauthorized_user)
			transitions = get_transitions(mr)
			self.assertFalse(any(tr["action"] == "Approve" for tr in transitions))
			with self.assertRaises((WorkflowPermissionError, WorkflowTransitionError)):
				apply_workflow(mr, "Approve")
			with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
				mr.submit()

	def test_05_negative_multi_item_acid_rollback(self):
		"""TC-NEG-04: Verifikasi pembatalan atomik multi-item ACID"""
		frappe.set_user("ka_teknisi@ptx.local")
		mr = frappe.get_doc(
			{
				"doctype": "Material Request",
				"material_request_type": "Material Issue",
				"company": "PT X",
				"transaction_date": nowdate(),
				"schedule_date": nowdate(),
				"set_warehouse": "Stores - PTX",
				"items": [
					{
						"item_code": "SPAREPART-TEST-01",
						"warehouse": "Stores - PTX",
						"qty": 2,  # Valid
						"uom": "Unit",
						"schedule_date": nowdate(),
					},
					{
						"item_code": "SPAREPART-TEST-02",
						"warehouse": "Stores - PTX",
						"qty": 20,  # Defisit
						"uom": "Unit",
						"schedule_date": nowdate(),
					},
				],
			}
		).insert()

		with self.assertRaises(frappe.ValidationError):
			apply_workflow(mr, "Submit for Approval")

		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "workflow_state"), "Draft")
		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "docstatus"), 0)

	def test_06_reject_transition(self):
		"""Verifikasi transisi Reject: Pending Approval -> Rejected oleh Operational Manager"""
		frappe.set_user("ka_teknisi@ptx.local")
		mr = frappe.get_doc(
			{
				"doctype": "Material Request",
				"material_request_type": "Material Issue",
				"company": "PT X",
				"transaction_date": nowdate(),
				"schedule_date": nowdate(),
				"set_warehouse": "Stores - PTX",
				"items": [
					{
						"item_code": "SPAREPART-TEST-04",
						"warehouse": "Stores - PTX",
						"qty": 2,
						"uom": "Unit",
						"schedule_date": nowdate(),
					}
				],
			}
		).insert()
		apply_workflow(mr, "Submit for Approval")
		assert mr.name is not None

		frappe.set_user("manager@ptx.local")
		mr_pending = frappe.get_doc("Material Request", mr.name)
		apply_workflow(mr_pending, "Reject")

		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "workflow_state"), "Rejected")
		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "docstatus"), 0)

	def test_07_before_submit_stock_drop(self):
		"""Verifikasi before_submit_fsm memblokir Approve jika stok tabBin turun setelah Pending Approval"""
		frappe.set_user("ka_teknisi@ptx.local")
		mr = frappe.get_doc(
			{
				"doctype": "Material Request",
				"material_request_type": "Material Issue",
				"company": "PT X",
				"transaction_date": nowdate(),
				"schedule_date": nowdate(),
				"set_warehouse": "Stores - PTX",
				"items": [
					{
						"item_code": "SPAREPART-TEST-02",
						"warehouse": "Stores - PTX",
						"qty": 8,  # Valid saat pengajuan (8 <= 10)
						"uom": "Unit",
						"schedule_date": nowdate(),
					}
				],
			}
		).insert()
		apply_workflow(mr, "Submit for Approval")

		# Simulasi stok berkurang menjadi 5 sebelum manager melakukan Approve
		frappe.set_user("Administrator")
		se_drop = frappe.get_doc(
			{
				"doctype": "Stock Entry",
				"stock_entry_type": "Material Issue",
				"purpose": "Material Issue",
				"company": "PT X",
				"items": [
					{
						"item_code": "SPAREPART-TEST-02",
						"s_warehouse": "Stores - PTX",
						"qty": 5,
						"uom": "Unit",
						"stock_uom": "Unit",
						"conversion_factor": 1,
						"basic_rate": 100000,
					}
				],
			}
		)
		se_drop.insert(ignore_permissions=True)
		se_drop.submit()

		frappe.set_user("manager@ptx.local")
		assert mr.name is not None
		mr_pending = frappe.get_doc("Material Request", mr.name)
		with self.assertRaises(frappe.ValidationError):
			apply_workflow(mr_pending, "Approve")
		self.assertEqual(frappe.db.get_value("Material Request", mr.name, "docstatus"), 0)

	def test_08_fsm_audit_log_recorded(self):
		"""Verifikasi pencatatan jejak audit ke DocType FSM Audit Log"""
		before_count = frappe.db.count("FSM Audit Log")
		frappe.set_user("ka_teknisi@ptx.local")
		mr = frappe.get_doc(
			{
				"doctype": "Material Request",
				"material_request_type": "Material Issue",
				"company": "PT X",
				"transaction_date": nowdate(),
				"schedule_date": nowdate(),
				"set_warehouse": "Stores - PTX",
				"items": [
					{
						"item_code": "SPAREPART-TEST-01",
						"warehouse": "Stores - PTX",
						"qty": 3,
						"uom": "Unit",
						"schedule_date": nowdate(),
					}
				],
			}
		).insert()
		apply_workflow(mr, "Submit for Approval")

		after_count = frappe.db.count("FSM Audit Log")
		self.assertGreater(after_count, before_count)
		latest_log = frappe.get_all(
			"FSM Audit Log",
			filters={"material_request": mr.name},
			fields=["event_type", "status", "item_code", "actual_qty"],
			order_by="creation desc",
			limit=1,
		)
		self.assertTrue(len(latest_log) == 1)
		self.assertEqual(latest_log[0].status, "Success (Pass)")
		self.assertEqual(latest_log[0].item_code, "SPAREPART-TEST-01")
		self.assertEqual(float(latest_log[0].actual_qty), 50.0)
