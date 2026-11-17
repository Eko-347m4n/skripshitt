# Arsitektur Teknis Aplikasi: Maintenance Inventory Integration (`skripshitt`)

## 1. Deskripsi Umum
Aplikasi `skripshitt` (modul: `Maintenance Inventory Integration`) adalah paket kustomisasi enterprise berbasis Frappe Framework v16 dan ERPNext v16 yang dirancang untuk mengintegrasikan alur operasional divisi pemeliharaan (*maintenance*) dan divisi pergudangan (*inventory*) pada PT X.

Aplikasi ini mengimplementasikan logika kontrol transaksional berbasis model matematika diskret **Finite State Machine (FSM)** dan prinsip **Dual-Layer Integrity Gate** guna mencegah penipisan stok, inkonsistensi saldo persediaan, dan kebocoran otorisasi birokrasi.

---

## 2. Model Matematis FSM

Model transisi status pengajuan suku cadang dimodelkan sebagai 5-tupel:
$$M = (Q, \Sigma, \delta, S, F)$$

Di mana:
1. **$Q$ (Himpunan Status)**:
   $$Q = \{\text{Draft}, \text{Pending Approval}, \text{Approved}, \text{Rejected}, \text{Completed}\}$$
2. **$\Sigma$ (Himpunan Aksi / Input Transisi)**:
   $$\Sigma = \{\text{Submit for Approval}, \text{Approve}, \text{Reject}, \text{Submit Stock Entry}\}$$
3. **$S$ (Status Awal)**:
   $$S = \text{Draft} \quad (\text{docstatus} = 0)$$
4. **$F$ (Status Akhir)**:
   $$F = \{\text{Completed}\} \quad (\text{docstatus} = 1)$$
5. **$\delta$ (Fungsi Transisi Berpelindung / Guard Condition)**:
   Fungsi transisi $\delta(q, \sigma)$ dikawal oleh fungsi pengondisian logistik $V(I_k, R_k)$:
   $$V(I_k, R_k) = \begin{cases} 1, & \text{jika } R_k \le I_k \\ 0, & \text{jika } R_k > I_k \end{cases}$$
   
   Jika $V(I_k, R_k) = 0$, fungsi transisi melempar eksepsi `frappe.throw` yang secara otomatis membatalkan transaksi basis data (ACID SQL Rollback) dan mengunci status dokumen tetap pada `Draft`.

---

## 3. Arsitektur Dual-Layer Integrity Gate

Integrasi menerapkan pemisahan tanggung jawab validasi dua lapis:

```
[ Form Peramban Web (Client-Side) ]
       │
       ▼ Lapis 1: Client Script Gate (public/js/material_request.js)
       │ - Event: qty change pada Material Request Item
       │ - Validasi batas bawah: Rk <= 0 di-reset seketika menjadi 1
       │ - Pop-up dialog peringatan instan (frappe.msgprint)
       │
       ▼ HTTP POST / RPC Call (Port 8006)
       │
[ Peladen Frappe Framework (Server-Side) ]
       │
       ▼ Lapis 2: Server Controller Hook (skripshitt/controllers/material_request.py)
       │ - Event: before_validate (Transition Gate)
       │   - Verifikasi ketat integer positif Rk > 0
       │   - Query saldo fisik aktual tabBin.actual_qty (Stores - PTX)
       │   - Evaluasi guard condition V(Ik, Rk)
       │ - Event: before_submit (Final Gate & RBAC Enforcement)
       │   - Verifikasi peran user: Wajib 'Operational Manager'
       │   - Blokir direct submission via REST API / scripting
       │   - Evaluasi stok final sebelum penguncian docstatus = 1
       │
       ▼ Event: on_submit Stock Entry (skripshitt/controllers/stock_entry.py)
       │ - Pemotongan otomatis tabBin.actual_qty di MariaDB
       │ - Transisi otomatis Material Request -> 'Completed'
       │ - Pencatatan latensi dan riwayat ke DocType 'FSM Audit Log'
```

---

## 4. Matriks Otorisasi Peran (RBAC Enforced)

| Role | DocType | Read | Write | Create | Submit | Cancel |
|---|---|:---:|:---:|:---:|:---:|:---:|
| `Maintenance User` | Issue | 1 | 1 | 1 | 0 | 0 |
| `Maintenance User` | Material Request | 1 | 1 | 1 | **0** | 0 |
| `Operational Manager`| Issue | 1 | 1 | 1 | 0 | 0 |
| `Operational Manager`| Material Request | 1 | 1 | 1 | **1** | **1** |
| `Stock User` | Stock Entry | 1 | 1 | 1 | **1** | **1** |
| `Stock User` | Material Request | 1 | 1 | 1 | 0 | 0 |

---

## 5. Struktur Direktori Repositori

```
apps/skripshitt/
├── pyproject.toml
├── README.md
├── docs/
│   ├── architecture.md
│   └── user_manual.md
└── skripshitt/
    ├── hooks.py
    ├── commands.py
    ├── controllers/
    │   ├── audit_logger.py
    │   ├── material_request.py
    │   └── stock_entry.py
    ├── fixtures/
    │   ├── custom_docperm.json
    │   ├── custom_field.json
    │   ├── role.json
    │   ├── workflow.json
    │   ├── workflow_action_master.json
    │   └── workflow_state.json
    ├── maintenance_inventory_integration/
    │   └── doctype/
    │       └── fsm_audit_log/
    │           ├── fsm_audit_log.json
    │           └── fsm_audit_log.py
    ├── public/
    │   └── js/
    │       ├── issue.js
    │       └── material_request.js
    └── tests/
        └── test_fsm.py
```
