# TABULARIUM: Simulasi Tata Kelola Pelindungan Data Pribadi (perusahaan pembiayaan Indonesia)

[English](README.md) | Bahasa Indonesia

Proyek portofolio yang menyimulasikan bulan pertama bekerja sebagai Data Protection Governance Staff di perusahaan pembiayaan kendaraan fiktif (PT Kirana Laju Finance). Semua perusahaan, orang, vendor, dan angka di repositori ini sintetis. Workbook dan laporan bulanan ditulis dalam bahasa Indonesia, sebagaimana dokumen internal perusahaan di Indonesia.

## Yang saya kerjakan
- **T1, permintaan Subjek Data Pribadi:** membersihkan 639 baris log Juli sampai September 2026 (duplikat dan baris tidak valid dikeluarkan dari perhitungan), lalu mengaudit permintaan terhadap tenggat 3 x 24 jam dalam Undang-Undang Nomor 27 Tahun 2022 tentang Pelindungan Data Pribadi (UU PDP), dihitung sebagai 72 jam kalender sejak permintaan diterima perusahaan. 136 dari 544 permintaan yang tenggatnya diatur UU PDP (25,0%) terlambat. Tingkat keterlambatan 52,4% untuk permintaan yang diterima di cabang, dibanding 15,0% di kanal lain, dan 48,7% untuk permintaan yang diterima Jumat mulai pukul 15.00 sampai Minggu.
- **T2, tinjauan akses:** memeriksa 519 akun sistem inti terhadap data HR dan matriks peran, khusus untuk pegawai yang sudah keluar dan hak ekspor massal. Ditemukan 19 akun aktif milik mantan pegawai (6 di antaranya login setelah tanggal keluar, dieskalasi sebagai dugaan akses tidak sah) dan 7 akun aktif yang fitur ekspor massalnya diaktifkan padahal perannya tidak mengizinkan.
- **T3, telemarketing:** memeriksa 4.067 panggilan terhadap Pasal 39 Peraturan Otoritas Jasa Keuangan Nomor 22 Tahun 2023 tentang Pelindungan Konsumen dan Masyarakat di Sektor Jasa Keuangan (POJK 22/2023): persetujuan dan penarikannya (ayat (1) dan (3)), hari dan jam penawaran (ayat (4) huruf a), serta perekaman (ayat (5)). 125 panggilan tertandai oleh minimal satu aturan. Vendor telemarketing melakukan 1.878 dari 4.067 panggilan, tetapi menyumbang 69 dari 125 panggilan tertandai. Hari libur nasional dan pengecualian atas persetujuan atau permintaan konsumen tidak tercatat di data simulasi, sehingga panggilan pada hari libur tidak diperiksa dan seluruh 29 panggilan di luar hari dan jam yang diizinkan dihitung sebagai temuan.
- **T4, register risiko:** enam risiko ditulis dengan pola penyebab, peristiwa, dan dampak, lalu diberi skor inheren dan residual pada matriks 5x5 beserta heat map.
- **T6, pelatihan, budaya, dan pelaporan:** analisis penyelesaian pelatihan dan kuis untuk 435 pegawai (84,6% menyelesaikan pelatihan dan 88,9% dari mereka lulus), program budaya sadar data dengan tiga kegiatan, rencana tindak lanjut, usulan perbaikan prosedur penanganan permintaan Subjek Data Pribadi dengan rencana uji coba PDCA, dan laporan bulanan untuk manajemen. Butir kuis terlemah (40,5% benar) menanyakan kapan tenggat 3 x 24 jam mulai dihitung untuk permintaan yang diterima di cabang, sejalan dengan keterlambatan cabang di T1.

Rencana berikutnya: T5, penilaian kesenjangan kesiapan terhadap PP 33/2026, yaitu peraturan pelaksanaan UU PDP yang berlaku 16 Januari 2027; sisa pemeriksaan T2 dan T3; serta modul RoPA dan penyaringan DPIA, kesiapan pemberitahuan Kegagalan Pelindungan Data Pribadi, dan tinjauan vendor serta prosesor.

## Validasi
Tiket inti T1 sampai T3: 308 dari 308 kasus ground truth terdeteksi di 12 aturan (recall 100,0%), tanpa false positive (presisi 100,0%). Ke-12 metrik ringkasan yang dikirim (angka tenggat, pelatihan, dan telemarketing) cocok dengan answer key. Hasil lengkap ada di [findings/validation_report.md](findings/validation_report.md), dalam bahasa Inggris karena merupakan keluaran skrip validasi.

## Alat yang dipakai
Excel 2019 (tabel dengan kolom bantu, PivotTable dan PivotChart, INDEX/MATCH, COUNTIFS, validasi data), Word, pustaka standar Python (pembuat data dan validator).

## Isi repositori
- `data/raw/`: dataset sintetis (seed 42)
- `data/_answer_key/`: ground truth, hanya dipakai untuk validasi
- `workbook/`: workbook analisis (log temuan, register risiko, heat map, dashboard KPI, rencana tindak lanjut, dan rencana budaya)
- `report/`: laporan bulanan (PDF) dan template laporan
- `findings/`: hasil ekspor pemeriksaan dan `validation_report.md`
- `sql/`: cek silang DuckDB opsional (belum dijalankan di versi ini)

## Kesalahan yang saya buat di awal
- Saya mengekspor dua file tinjauan akses saat filter belum aktif, sehingga seluruh 519 ID akun ikut terkirim dan validator menandai 1.012 false positive (presisi 15,3%). Sekarang saya mengecek jumlah baris di status bar sebelum setiap ekspor.
- Dua aksi pertama di rencana tindak lanjut bertanggal target lebih awal dari tanggal laporan, sehingga laporan akan menampilkannya sudah terlambat pada hari diterbitkan. Ini tertangkap saat review. Kedua tanggal saya geser ke setelah tanggal laporan, dan sekarang setiap tanggal target saya cocokkan dengan tanggal laporan.
- Sebuah kata yang bukan alamat sel terketik di Name Box Excel dan diam-diam membuat satu named range liar. Ini tertangkap saat review, lalu saya menghapusnya lewat Name Manager sebelum publikasi.

## Penafian
Ini simulasi portofolio. PT Kirana Laju Finance serta semua orang, vendor, dan angka di repositori ini fiktif dan dibuat sebagai data sintetis (seed 42). Proyek ini tidak berafiliasi dengan perusahaan nyata mana pun, dan kemiripan nama hanya kebetulan. Isi repositori ini bukan nasihat hukum.

## Rujukan hukum dan koreksi

Rujukan UU PDP dan POJK 22/2023 di Findings_Log, Risk_Register, dan laporan bulanan dicek terhadap naskah resmi per 12 November 2026:
- UU 27/2022: [naskah resmi, JDIH Kemenkeu](https://jdih.kemenkeu.go.id/download/46c17b53-4a45-411c-9b76-c6799e5769fc/UU_Nomor_27_Tahun_2022%20Perlindungan%20Data%20Pribadi.pdf)
- POJK 22/2023: [naskah resmi, OJK](https://www.ojk.go.id/id/regulasi/Documents/Pages/Pelindungan-Konsumen-dan-Masyarakat-di-Sektor-Jasa-Keuangan/POJK%2022%20Tahun%202023%20Pelindungan%20Konsumen%20dan%20Masyarakat%20di%20Sektor%20Jasa%20Keuangan.pdf)

Putusan Mahkamah Konstitusi atas UU PDP juga dicek pada tanggal yang sama. Dari putusan yang ditemukan, hanya Putusan Nomor 151/PUU-XXII/2024 yang dikabulkan. Putusan itu menyangkut Pasal 53 (penunjukan pejabat atau petugas yang melaksanakan fungsi Pelindungan Data Pribadi), yang hanya dikutip di sheet Gap_PP33 yang belum dikerjakan, bersama putusan tersebut.

[Peraturan Otoritas Jasa Keuangan Nomor 38 Tahun 2025 (POJK 38/2025)](https://ojk.go.id/id/regulasi/Pages/POJK-38-Tahun-2025-Gugatan-oleh-OJK-untuk-Pelindungan-Konsumen-di-Sektor-Jasa-Keuangan.aspx), yang berlaku sejak 22 Desember 2025, mencabut Pasal 98 ayat (1) huruf b, Pasal 99, dan Pasal 100 POJK 22/2023. Tidak satu pun pasal itu dikutip di proyek ini.

Nomor pasal PP 33/2026 di workbook, sebagian besar di sheet Gap_PP33, berasal dari ringkasan sekunder dan belum dicocokkan dengan naskah resmi.

Nama peraturan di README.md (bahasa Inggris) adalah terjemahan tidak resmi. Yang resmi hanya naskah berbahasa Indonesia.

Kalau Anda menemukan rujukan yang keliru atau sudah tidak berlaku, silakan buka issue di repositori ini. Setiap koreksi dicatat di CHANGELOG.md beserta tanggalnya.

## Peran saya dan bantuan AI
Blueprint proyek, pembuat data sintetis, skrip validasi, skrip pembersih jejak folder, cek silang SQL, dan template laporan disiapkan dengan bantuan AI. Saya mengerjakan analisis di Excel, mengekspor dan memvalidasi hasilnya, serta mencatat temuan. Teks naratif temuan, register risiko, rencana budaya, rencana tindak lanjut, laporan bulanan, dan README ini (dua bahasa) disusun dengan bantuan AI, lalu saya masukkan ke workbook, laporan, dan repositori ini. Sebelum publikasi, saya mencocokkan rencana tindak lanjut di workbook dengan laporan. Pengecekan rujukan hukum dilakukan dengan bantuan AI terhadap naskah resmi yang ditautkan di atas.

## Lisensi
Kode (`*.py`, `*.sql`) dirilis dengan MIT License (lihat LICENSE). Dokumen dan data sintetis dirilis dengan CC BY 4.0. Naskah lengkap peraturan tidak disertakan di repositori ini; UU PDP dan POJK 22/2023 ditautkan ke sumber resminya di atas.