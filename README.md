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
   **Status: parsial** — 6 subtes pertama OK tanpa satu
   pun error (termasuk `<adc,sbc> hl` yang terpanjang),
   4,31 miliar instruksi ditempuh sebelum larian terputus
   restart lingkungan; larian penuh berlanjut dengan
   checkpoint/resume (lihat CATATAN.md). ZEXALL di luar
   lingkup (dinyatakan sejak awal).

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
- Irisan 3: **parsial** — 6 subtes ZEXDOC OK, 0 error;
  larian penuh masih berjalan dengan checkpoint.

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
