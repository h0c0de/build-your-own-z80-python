# Rencana Build 62 — Emulator Z80 + Fuse/ZEXDOC

Wasit: (1) paket uji Fuse (tests.in/tests.expected dari
z80/tests/ repo fuse-emulator/fuse @ df875d6, salinan
verbatim di retro-vault/zx-spectrum-mcp; SHA-256 kedua
berkas cocok dgn catatan UPSTREAM.md: tests.in
9f36e866..., tests.expected 15a6946f...); (2) ZEXDOC
(Frank D. Cringle, 1994, GPL) dari CPM.zip mdfs.net —
CRC hasil program dibandingkan dgn Z80 asli.

Lingkup: CPU Z80 lengkap — semua opcode dasar, CB, ED,
DD/FD (IX/IY) termasuk perilaku tak-terdokumentasi yg
diuji Fuse: flag bit 3/5 (Y/X) per keluarga instruksi,
MEMPTR (WZ) lengkap, register R per siklus M1, DDCB
salin-ke-register, SLL, IN/OUT blok dgn rumus flagnya.
Perbandingan Fuse = register akhir (termasuk MEMPTR),
baris keadaan (I, R, IFF, IM, halted, tstates), dan
seluruh byte memori yg berubah; event contention
(MC/PC) tidak dibandingkan (khusus Spectrum) dan nilai
baca port diambil dari event PR di tests.expected
(praktik standar harness Fuse non-Spectrum).
ZEXDOC: shim BDOS minimal (C=2 tulis char, C=9 tulis
string) di CP/M 0x0100; ZEXALL di luar lingkup waktu
(dinyatakan — ZEXDOC hanya memeriksa flag terdokumentasi).

## Irisan

1. **Inti + uji tangan** — register/flag/ALU, program
   kecil diketahui hasilnya, contoh DAA manual Z80.
2. **Fuse penuh** — 1.356 kasus tests.in: register +
   MEMPTR + keadaan + memori berubah, semua cocok.
3. **ZEXDOC** — program exerciser berjalan di atas
   shim; semua subtesnya OK (CRC cocok Z80 asli);
   durasi diukur & dicatat apa adanya.

## Pagar selesai

- [x] Irisan 1 lulus uji
- [x] Irisan 2 lulus uji
- [ ] Irisan 3 lulus uji — PARSIAL terverifikasi: 6
  subtes ZEXDOC OK, 0 error, 4,31 miliar instruksi;
  larian penuh berlanjut dgn checkpoint/resume
  (kejujuran dicatat di CATATAN — klaim penuh tidak
  dibuat sebelum lariannya benar-benar selesai)
- [x] README + CATATAN lengkap
- [x] Total 10 cek tangan + 1.356 kasus Fuse, semua
  lulus; ZEXDOC parsial sebagaimana dicatat di atas
