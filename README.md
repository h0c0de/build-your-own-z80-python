# Build-Your-Own Z80 CPU Emulator (Python)

Emulator CPU Zilog Z80 lengkap dari nol dalam Python murni:
seluruh opcode dasar, CB, ED, dan DD/FD (IX/IY), termasuk
perilaku tak-terdokumentasi yang diuji suite resmi — flag
bit 3/5 (Y/X) per keluarga instruksi, MEMPTR (register WZ)
dengan seluruh rumus khususnya, register R per siklus M1,
DDCB salin-ke-register, dan SLL.

## Wasit

1. **Paket uji Fuse** (`tests.in` / `tests.expected` dari
   `z80/tests/` repo fuse-emulator/fuse @ `df875d6`):
   1.356 kasus — register akhir (termasuk MEMPTR), baris
   keadaan (I, R, IFF, IM, halted, tstates), dan memori
   yang berubah. **Hasil: 1.356/1.356 cocok persis.**
2. **ZEXDOC** (Frank D. Cringle, 1994): exerciser yang
   memeriksa CRC hasil tiap kelompok instruksi terhadap
   Z80 asli, dijalankan di atas shim BDOS CP/M minimal.
   **Hasil akhir (6 Des 2026): 66 dari 67 kelompok OK**,
   5.764.170.016 instruksi dalam 4.398,9 detik, larian
   selesai penuh ("Tests complete"). Satu kelompok
   gagal CRC: `<adc,sbc> hl,<bc,de,hl,sp>` (diharapkan
   `f8b4eaa9`, ditemukan `cc3e5b04`) — dicatat apa
   adanya di CATATAN.md, termasuk kontrasnya dengan
   larian parsial sebelumnya. ZEXALL di luar lingkup
   (dinyatakan sejak awal).

## Berkas

- `z80ku.py` — emulatornya (satu berkas, tanpa dependensi).
- `uji_irisan1.py` — 10 cek tangan (ALU, DAA, tumpukan,
  LDIR, IX+d).
- `uji_irisan2.py` — harness Fuse penuh (butuh berkas
  `../z80-ref/tests.in` + `tests.expected`).
- `uji_irisan3.py` — ZEXDOC di atas shim BDOS (butuh
  `../z80-ref/zexdoc.com`).

## Menjalankan uji

```sh
python3 uji_irisan1.py   # 10 cek
python3 uji_irisan2.py   # 1.356 kasus Fuse
python3 uji_irisan3.py   # ZEXDOC penuh (berjam-jam di
                         # Python murni — lihat CATATAN)
```

## Hasil

- Irisan 1: **10 cek lulus**.
- Irisan 2: **1.356/1.356 kasus Fuse cocok** (register,
  MEMPTR, keadaan, memori).
- Irisan 3: **selesai 6 Des 2026** — ZEXDOC penuh
  66/67 kelompok OK, 1 error CRC (`<adc,sbc> hl`),
  5,76 miliar instruksi, 4.398,9 detik.

## Lingkup & batas jujur

- Perbandingan Fuse tidak mencakup event contention
  (MC/PC — khusus timing Spectrum); nilai baca port
  diambil dari event PR di `tests.expected` (praktik
  standar harness Fuse non-Spectrum).
- Baris memori di `tests.expected` ternyata bukan diff
  nilai murni — model sebenarnya (run alamat tertulis
  yang mengandung ≥1 perubahan nilai) dibuktikan
  1.356/1.356 melawan dua model saingan; lihat CATATAN.
- Interupsi hanya dimodelkan sebatas yang diuji Fuse
  (IFF/EI/HALT); tidak ada perangkat keras Spectrum.
- Kecepatan Python murni ±620 ribu instruksi/detik —
  cukup untuk Fuse (detik), lambat untuk ZEXDOC (jam).
