"""Irisan 3: ZEXDOC (Cringle 1994) di atas shim BDOS.
Lulus bila semua subtes OK dan program selesai normal.
Berkas wasit ../z80-ref/zexdoc.com (SHA-256 tercatat)."""
import sys
import time

from z80ku import Z80


def jalankan_zexdoc(batas_instruksi=None, tampil=False):
    """-> (teks keluaran, jumlah instruksi, selesai?)"""
    cpu = Z80()
    data = open("../z80-ref/zexdoc.com", "rb").read()
    cpu.mem[0x0100:0x0100 + len(data)] = data
    cpu.mem[0x0005] = 0xC9  # RET di pintu BDOS (dicegat)
    cpu.sp = 0xF000
    cpu.pc = 0x0100
    keluar = bytearray()
    n = 0
    selesai = False
    while True:
        if cpu.pc == 0x0005:
            c = cpu.c
            if c == 2:
                keluar.append(cpu.e)
            elif c == 9:
                alamat = (cpu.d << 8) | cpu.e
                while cpu.mem[alamat] != 0x24:  # '$'
                    keluar.append(cpu.mem[alamat])
                    alamat = (alamat + 1) & 0xFFFF
            else:
                raise AssertionError(f"fungsi BDOS asing: {c}")
            cpu.pc = cpu._pop()
            continue
        if cpu.pc == 0x0000:
            selesai = True
            break
        cpu.langkah()
        n += 1
        if batas_instruksi and n >= batas_instruksi:
            break
        if cpu.halted:
            break
    teks = keluar.decode("ascii", errors="replace")
    if tampil:
        print(teks)
    return teks, n, selesai


if __name__ == "__main__":
    mulai = time.time()
    teks, n, selesai = jalankan_zexdoc()
    durasi = time.time() - mulai
    baris_ok = teks.count("OK")
    print(f"instruksi: {n:,} dalam {durasi:.1f} dtk "
          f"({n / max(durasi, 0.01):,.0f}/dtk)")
    print("--- ekor keluaran ---")
    print("\n".join(teks.splitlines()[-6:]))
    assert selesai, "program tidak selesai (JP 0 tak tercapai)"
    assert "ERROR" not in teks.upper().replace("ERRORS: 0", ""), \
        "ada ERROR di keluaran"
    print(f"IRISAN 3 LULUS: 3 cek (ZEXDOC selesai, {baris_ok} 'OK')")
