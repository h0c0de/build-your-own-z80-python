# Catatan Build 62 — Z80 + Fuse/ZEXDOC

## Irisan 1 — Inti + uji tangan (10 cek)

CPU ditulis sebagai penerjemah per-opcode dengan tabel
flag SZ53 (sign/zero/bit5/bit3 + paritas) dan rumus flag
khusus per keluarga (INC/DEC, ADD/ADC/SUB/SBC/CP 8 & 16
bit, DAA dari tabel contoh manual Z80, logika/rotasi).
Uji tangan: jumlah 1..10, DAA 15+27→0x42 dan 99+99→0x98
+carry, PUSH/POP + CALL/RET, LDIR, muat/simpan IX+d.

## Irisan 2 — Fuse penuh (1.356 kasus)

Run pertama: 63/1.356 gagal. Semua kegagalan terlacak ke
MEMPTR (WZ) dan satu bug harness. Aturan yang diturunkan
dari data tests.in/tests.expected (bukan dari ingatan):

1. **JR/JR cc/DJNZ saat lompat: WZ = alamat target.**
   Tak lompat: tak berubah.
2. **LD (nn),A: WZ = (A<<8) | ((nn+1) & 0xFF)** — pola
   yang sama dengan LD (BC),A; sedangkan LD (nn),HL dan
   LD (nn),rp (ED) tetap nn+1 polos.
3. **SCF/CCF: bit Y/X = (A | F lama) & 0x28** — bukan
   dari A saja (uji 37_1: A=0x00, F=0xff → F'=0xed).
4. **HALT: PC tetap menunjuk instruksi HALT** (PC -= 1
   saat eksekusi; langkah saat halted tak menggeser PC).
5. **JP (HL)/(IX)/(IY): WZ TIDAK berubah.**
6. **IN A,(n) / OUT (n),A: WZ = (A<<8) | ((n+1) & 0xFF)**
   — kenaikan hanya di byte rendah (uji d3_4: A=0xa2,
   n=0xff → WZ=0xa200, bukan 0xa300).
7. **Blok I/O — rumus WZ** (B_before = B sebelum turun):
   INI/INIR `(B_before<<8)|((C+1)&0xFF)`; IND/INDR
   `(B_before<<8)|((C-1)&0xFF)`; OUTI/OTIR `port+1`;
   OUTD/OTDR `port-1` (port dihitung dari B sesudah turun).
8. **OUTI/OTIR/OUTD/OTDR: rumus flag k memakai L dari
   HL SESUDAH berubah** (uji eda3_04), bukan sebelumnya.
9. **Jalur ulang blok memori: WZ = alamat byte opcode**
   (PC instruksi + 1). LDI/LDD sendiri tak mengubah WZ,
   jadi LDIR yang selesai menyisakan WZ = PC+1 dari
   pengulangan terakhirnya; CPI +1 / CPD −1 per eksekusi
   lalu tertimpa PC+1 saat mengulang — dibuktikan oleh
   enam titik data CPIR/CPDR (termasuk CPIR 4 eksekusi
   yang berakhir PC+2 karena eksekusi terakhirnya
   *berhenti oleh kecocokan*, bukan pengulangan).
10. **Asimetri terbukti: INI/OUTI yang mengulang TIDAK
    menimpa WZ dengan PC+1** — WZ tetap rumus eksekusi
    terakhir (uji edb2_1/edb3_1/edba_1/edbb_1, masing-
    masing tepat 1 eksekusi berulang, durasi 21 tstate).
11. **Bug harness, bukan CPU**: baris "memori berubah"
    di tests.expected ternyata = *run maksimal alamat
    yang DITULIS dan berurutan, yang mengandung ≥1
    perubahan nilai, dicantumkan dengan nilai akhirnya*.
    CALL yang mendorong byte 0x00 di atas memori 0x00
    tetap tercantum (karena satu run dengan tetangganya
    yang berubah); RES (HL) yang menulis nilai yang sama
    di alamat terisolasi tidak tercantum. Model ini
    dibuktikan 1.356/1.356 melawan model diff-nilai dan
    model isi-0xFF. Harness kini menjejak alamat tertulis
    lewat subkelas `Memori` dan membandingkan per model
    run tersebut.

Hasil akhir: **1.356/1.356 kasus cocok** — register,
MEMPTR, baris keadaan, dan memori.

## Irisan 3 — ZEXDOC (selesai 6 Des 2026, 66/67 OK)

Shim BDOS minimal: program dimuat di 0x0100, pintu BDOS
di 0x0005 dicegat (C=2 tulis karakter di E, C=9 tulis
string berujung '$' di DE), selesai saat lompat ke
0x0000. Probe awal: ±594 ribu instruksi/detik.

Kronologi larian penuh (dicatat apa adanya):

- Larian 1 hilang tanpa hasil: keluaran ter-buffer dan
  proses mati oleh restart lingkungan (±1 jam berjalan).
- Larian 2 (log progres ter-flush tiap 5 juta
  instruksi): mencapai **4.313.810.756 instruksi dalam
  6.936 detik** — 6 subtes OK tanpa error: `<adc,sbc>
  hl,<bc,de,hl,sp>`, `add hl`, `add ix`, `add iy`,
  `aluop a,nn`, `aluop a,<b,c,d,e,h,l,(hl),a>` — lalu
  mati lagi oleh restart lingkungan di tengah subtes
  `aluop a,<ixh,ixl,iyh,iyl>`.
- Larian 3 berjalan dengan **checkpoint/resume**:
  seluruh keadaan CPU + memori 64KB + keluaran disimpan
  atomik tiap 50 juta instruksi, jadi restart berikutnya
  tidak lagi mengulang dari nol.

Kesimpulan irisan saat itu: **parsial terverifikasi** —
tidak ada satu pun error CRC pada 6 subtes pertama, dan
bukti konformansi utama build ini adalah Fuse
1.356/1.356. Klaim "ZEXDOC penuh lulus" tidak dibuat
sebelum larian 3 selesai. ZEXALL tetap di luar lingkup
(dinyatakan di RENCANA sejak awal).

### Hasil akhir larian 3 (6 Des 2026)

Larian checkpoint/resume **selesai penuh** pada
6 Des 2026 pukul 21:53 WITA (mtime log
`../z80-ref/zexdoc-run.log`). Baris ringkasan log:

```
RINGKASAN: selesai=True halted=False
instruksi=5,764,170,016 durasi=4398.9dtk
ok_count=66 ada_error=True
```

- **66 dari 67 kelompok instruksi OK**, ditutup
  "Tests complete".
- **1 error CRC**: kelompok pertama
  `<adc,sbc> hl,<bc,de,hl,sp>` — CRC diharapkan
  `f8b4eaa9`, ditemukan `cc3e5b04`.
- Total **5.764.170.016 instruksi** dalam
  **4.398,9 detik** (±73,3 menit, ±1,31 juta
  instruksi/detik).

Catatan jujur: hasil ini **berbeda** dari larian 2,
yang mencatat subtes `<adc,sbc> hl` yang sama sebagai
OK tanpa error. Penyebab selisihnya (perubahan
emulator sesudah larian 2, atau keadaan hasil resume
checkpoint) **belum diinvestigasi** — jadi klaim yang
sah adalah "ZEXDOC penuh selesai, 66/67 OK, 1 error
CRC pada adc/sbc hl", bukan "ZEXDOC lulus penuh".
Bukti konformansi utama build ini tetap Fuse
1.356/1.356.
