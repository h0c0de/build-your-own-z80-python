"""Irisan 2: paket uji Fuse penuh (1.356 kasus).
Berkas wasit di ../z80-ref/ (SHA-256 terverifikasi).
Perbandingan: register akhir + MEMPTR, baris keadaan
(I, R, IFF1, IFF2, IM, halted, tstates), dan himpunan
byte memori yg berubah. Event contention tak
dibandingkan; nilai baca port dari event PR."""
import re
import sys

from z80ku import Z80

REF = "../z80-ref/"
cek = 0
gagal = []


def periksa(kondisi, pesan):
    global cek
    cek += 1
    assert kondisi, pesan


def baca_uji_in(path):
    uji = []
    baris = open(path).read().split("\n")
    i = 0
    while i < len(baris):
        nama = baris[i].strip()
        i += 1
        if not nama:
            continue
        reg = baris[i].split()
        i += 1
        keadaan = baris[i].split()
        i += 1
        mem = []
        while True:
            token = baris[i].split()
            i += 1
            if token == ["-1"]:
                break
            alamat = int(token[0], 16)
            data = [int(t, 16) for t in token[1:-1]]
            mem.append((alamat, data))
        uji.append({
            "nama": nama,
            "reg": [int(x, 16) for x in reg],
            "i": int(keadaan[0], 16), "r": int(keadaan[1], 16),
            "iff1": int(keadaan[2]), "iff2": int(keadaan[3]),
            "im": int(keadaan[4]), "halted": int(keadaan[5]),
            "durasi": int(keadaan[6]),
            "mem": mem,
        })
    return uji


RE_EVENT = re.compile(
    r"^\s*\d+ (MC|MR|MW|PR|PW|PC) ([0-9a-f]{4})(?: ([0-9a-f]{2}))?$")
RE_MEM = re.compile(r"^[0-9a-f]{4}(?: [0-9a-f]{2})+ -1$")


def baca_uji_expected(path):
    uji = {}
    baris = open(path).read().split("\n")
    i = 0
    while i < len(baris):
        nama = baris[i].strip()
        i += 1
        if not nama:
            continue
        pr = []
        while i < len(baris):
            m = RE_EVENT.match(baris[i])
            if not m:
                break
            if m.group(1) == "PR":
                pr.append(int(m.group(3), 16))
            i += 1
        reg = [int(x, 16) for x in baris[i].split()]
        i += 1
        keadaan = baris[i].split()
        i += 1
        mem = {}
        while i < len(baris) and RE_MEM.match(baris[i].strip()):
            token = baris[i].split()
            alamat = int(token[0], 16)
            for j, t in enumerate(token[1:-1]):
                mem[alamat + j] = int(t, 16)
            i += 1
        uji[nama] = {
            "reg": reg, "pr": pr, "mem": mem,
            "i": int(keadaan[0], 16), "r": int(keadaan[1], 16),
            "iff1": int(keadaan[2]), "iff2": int(keadaan[3]),
            "im": int(keadaan[4]), "halted": int(keadaan[5]),
            "tstates": int(keadaan[6]),
        }
    return uji


def jalankan(satu, harapan):
    cpu = Z80()
    (af, bc, de, hl, af2, bc2, de2, hl2, ix, iy, sp, pc,
     wz) = satu["reg"]
    cpu.a, cpu.f = af >> 8, af & 0xFF
    cpu.b, cpu.c = bc >> 8, bc & 0xFF
    cpu.d, cpu.e = de >> 8, de & 0xFF
    cpu.h, cpu.l = hl >> 8, hl & 0xFF
    cpu.a2, cpu.f2 = af2 >> 8, af2 & 0xFF
    cpu.b2, cpu.c2 = bc2 >> 8, bc2 & 0xFF
    cpu.d2, cpu.e2 = de2 >> 8, de2 & 0xFF
    cpu.h2, cpu.l2 = hl2 >> 8, hl2 & 0xFF
    cpu.ix, cpu.iy, cpu.sp, cpu.pc = ix, iy, sp, pc
    cpu.wz = wz
    cpu.i, cpu.r = satu["i"], satu["r"]
    cpu.iff1, cpu.iff2 = satu["iff1"], satu["iff2"]
    cpu.im = satu["im"]
    cpu.halted = bool(satu["halted"])
    awal = {}
    for alamat, data in satu["mem"]:
        for j, b in enumerate(data):
            cpu.mem[alamat + j] = b
            awal[alamat + j] = b
    antre_pr = list(harapan["pr"])

    def baca_port(port):
        return antre_pr.pop(0) if antre_pr else 0xFF

    cpu.baca_port = baca_port
    cpu.mem.jejak = set()
    while cpu.tstates < satu["durasi"]:
        cpu.langkah()
    jejak = cpu.mem.jejak
    cpu.mem.jejak = None
    # kumpulkan keadaan akhir
    dapat_reg = [
        (cpu.a << 8) | cpu.f, (cpu.b << 8) | cpu.c,
        (cpu.d << 8) | cpu.e, (cpu.h << 8) | cpu.l,
        (cpu.a2 << 8) | cpu.f2, (cpu.b2 << 8) | cpu.c2,
        (cpu.d2 << 8) | cpu.e2, (cpu.h2 << 8) | cpu.l2,
        cpu.ix, cpu.iy, cpu.sp, cpu.pc, cpu.wz,
    ]
    masalah = []
    nama_reg = ["AF", "BC", "DE", "HL", "AF'", "BC'", "DE'",
                "HL'", "IX", "IY", "SP", "PC", "MEMPTR"]
    for nm, d, h in zip(nama_reg, dapat_reg, harapan["reg"]):
        if d != h:
            masalah.append(f"{nm}: dapat {d:04x} harap {h:04x}")
    for nm, d, h in (("I", cpu.i, harapan["i"]),
                     ("R", cpu.r, harapan["r"]),
                     ("IFF1", cpu.iff1, harapan["iff1"]),
                     ("IFF2", cpu.iff2, harapan["iff2"]),
                     ("IM", cpu.im, harapan["im"]),
                     ("HALTED", int(cpu.halted), harapan["halted"]),
                     ("TSTATES", cpu.tstates, harapan["tstates"])):
        if d != h:
            masalah.append(f"{nm}: dapat {d} harap {h}")
    # Model wilayah Fuse (terbukti 1356/1356): baris
    # memori expected = run maksimal alamat tertulis yg
    # berurutan & mengandung >= 1 perubahan nilai,
    # dicantumkan dgn nilai akhirnya.
    berubah = {}
    run = []
    for alamat in sorted(jejak):
        if run and alamat != run[-1] + 1:
            if any(cpu.mem[a] != awal.get(a, 0) for a in run):
                for a in run:
                    berubah[a] = cpu.mem[a]
            run = []
        run.append(alamat)
    if run and any(cpu.mem[a] != awal.get(a, 0) for a in run):
        for a in run:
            berubah[a] = cpu.mem[a]
    if berubah != harapan["mem"]:
        kunci = set(berubah) ^ set(harapan["mem"])
        contoh = sorted(kunci)[:3]
        masalah.append(
            f"MEM beda di {['%04x' % k for k in contoh]}: "
            f"dapat {['%02x' % berubah.get(k, -1) if k in berubah else '..' for k in contoh]} "
            f"harap {['%02x' % harapan['mem'].get(k, -1) if k in harapan['mem'] else '..' for k in contoh]}")
    return masalah


def main():
    semua = baca_uji_in(REF + "tests.in")
    harapan = baca_uji_expected(REF + "tests.expected")
    periksa(len(semua) == 1356, f"jumlah uji: {len(semua)}")
    for satu in semua:
        masalah = jalankan(satu, harapan[satu["nama"]])
        if masalah:
            gagal.append((satu["nama"], masalah))
    for nama, masalah in gagal[:15]:
        print(f"GAGAL {nama}: {'; '.join(masalah)}")
    periksa(not gagal,
            f"{len(gagal)}/1356 kasus Fuse gagal")
    print(f"IRISAN 2 LULUS: {cek} cek "
          f"(1356 kasus Fuse cocok semua)")


if __name__ == "__main__":
    main()
