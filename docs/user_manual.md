# Panduan Operasional Pengguna (User Operating Procedure)
Aplikasi: **Maintenance Inventory Integration (`skripshitt`)**

---

## 1. Akun Pengguna & Kredensial Uji Coba

| Peran Operasional | Username / ID Login | Kata Sandi | Desk Workspace |
|---|---|---|---|
| Teknisi Operasional & R&D | `teknisi1@ptx.local` | `Skripsi2026!` | Support & Maintenance |
| Kepala Teknisi Pemeliharaan | `ka_teknisi@ptx.local` | `Skripsi2026!` | Support & Maintenance |
| Manajer Operasional PT X | `manager@ptx.local` | `Skripsi2026!` | Operational Management |
| Staf Gudang Suku Cadang | `stafgudang@ptx.local` | `Skripsi2026!` | Stock / Inventory |
| Administrator Sistem | `Administrator` | `admin` | Full System Access |

Alamat Akses Web Desk: `http://localhost:8006`

---

## 2. Prosedur Operasional 4 Tahap Digital

### Tahap 1: Inisiasi Laporan Gangguan Mesin (DocType Issue)
1. Masuk (*login*) sebagai **Teknisi** (`teknisi1@ptx.local`).
2. Buka menu **Support** $\rightarrow$ **Issue** $\rightarrow$ klik **Add Issue**.
3. Isi kolom:
   - **Subject**: Ringkasan indikasi kerusakan mesin (misal: "Getaran Abnormal pada Spindle Mesin CNC").
   - **Kode Mesin Produksi / Instrumen R&D (`custom_asset_id`)**: Pilih kode aset mesin terkait (misal: `MSN-PROD-CNC-01`).
   - **Priority**: Tingkat urgensi perbaikan (`Low`, `Medium`, `High`, `Urgent`).
   - **Description**: Gejala fisik kerusakan dan analisis awal teknisi.
4. Klik **Save**. Dokumen tersimpan dengan status **Open**.
5. Tombol aksi baru **Actions $\rightarrow$ Buat Material Request** akan otomatis muncul pada bilah atas form.

---

### Tahap 2: Pengajuan Permohonan Suku Cadang (DocType Material Request)
1. Klik tombol **Buat Material Request** pada dokumen Issue, atau buka menu **Stock** $\rightarrow$ **Material Request** $\rightarrow$ **Add Material Request**.
2. Kolom **Tipe Permintaan** otomatis terisi `Material Issue`.
3. Kolom **Referensi Tiket Gangguan (`custom_issue_link`)** otomatis tertaut ke nomor tiket Issue terkait.
4. Pada tabel **Items**:
   - Pilih kode suku cadang pada kolom `Item Code` (misal: `SPAREPART-TEST-01`).
   - Masukkan kuantitas yang dibutuhkan pada kolom `Quantity`.
   - Pastikan gudang sumber (`Target Warehouse`) mengarah ke gudang utama `Stores - PTX`.
   - *Catatan Lapis 1*: Jika teknisi memasukkan kuantitas $\le 0$, antarmuka akan memunculkan dialog pop-up peringatan dan mengembalikan nilai kuantitas ke 1 secara otomatis.
5. Klik **Save** (status dokumen: **Draft**).
6. Klik tombol **Submit for Approval**.
   - *Evaluasi Lapis 2*: Peladen mengeksekusi fungsi FSM Transition Gate.
   - **Kasus Sukses ($R_k \le I_k$)**: Dokumen beralih status menjadi **Pending Approval**.
   - **Kasus Defisit ($R_k > I_k$)**: Sistem melempar dialog kesalahan merah (*frappe.throw*), transaksi dibatalkan (SQL Rollback), dan status dokumen tetap tertahan pada **Draft**.

---

### Tahap 3: Otorisasi Persetujuan Digital (Manajer Operasional)
1. Masuk (*login*) sebagai **Manajer Operasional** (`manager@ptx.local`).
2. Buka daftar **Material Request**, pilih filter status **Pending Approval**.
3. Buka dokumen yang diajukan oleh divisi pemeliharaan.
4. Tinjau justifikasi kerusakan mesin dan ketersediaan stok fisik di gudang.
5. Pilih aksi:
   - **Approve**: Dokumen disetujui, docstatus terkunci menjadi `1` (Approved). Notifikasi persetujuan tercatat pada log aktivitas.
   - **Reject**: Pengajuan ditolak. Dokumen otomatis dialihkan kembali ke status **Draft** agar teknisi dapat merevisi kuantitas suku cadang sesuai rekomendasi manajer.

---

### Tahap 4: Eksekusi Pengeluaran Fisik Barang Gudang (DocType Stock Entry)
1. Masuk (*login*) sebagai **Staf Gudang** (`stafgudang@ptx.local`).
2. Buka **Material Request** yang telah berstatus **Approved**.
3. Klik tombol **Create $\rightarrow$ Issue Material**. Dokumen **Stock Entry** (Material Issue) akan terbentuk secara otomatis dengan nomor referensi terkait.
4. Periksa kesesuaian fisik suku cadang di rak penyimpanan.
5. Klik **Submit**.
6. Sistem memotong saldo fisik `tabBin.actual_qty` secara seketika dan pemicu kejadian peladen (*on_submit*) otomatis memperbarui status `Material Request` menjadi **Completed**.

---

## 3. Pemantauan Jejak Audit (DocType FSM Audit Log)
1. Masuk sebagai **Administrator** atau **Manajer Operasional**.
2. Ketik **FSM Audit Log** pada bilah pencarian Awesome Bar Frappe.
3. Seluruh riwayat pengujian, waktu eksekusi milidetik, pengguna yang mengeksekusi, status evaluasi (*Success / Rollback / Unauthorized*), dan saldo pengecekan stok MariaDB dapat diaudit secara transparan.
