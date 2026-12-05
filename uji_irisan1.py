"""Irisan 1: uji tangan — program kecil + contoh manual."""
from z80ku import Z80

cek = 0


def periksa(kondisi, pesan):
    global cek
    cek += 1
    assert kondisi, pesan


def muat(cpu, alamat, data):
    cpu.mem[alamat:alamat + len(data)] = data


# program: jumlahkan 1..10 ke A, simpan ke (0x2000)
# LD A,0 / LD B,10 / loop: ADD A,B / DJNZ loop / LD (0x2000),A / HALT
cpu = Z80()
muat(cpu, 0, bytes([
    0x3E, 0x00,        # LD A,0
    0x06, 0x0A,        # LD B,10
    0x80,              # ADD A,B
    0x10, 0xFD,        # DJNZ -3
    0x32, 0x00, 0x20,  # LD (0x2000),A
    0x76,              # HALT
]))
while not cpu.halted:
    cpu.langkah()
periksa(cpu.a == 55, f"jumlah 1..10 = {cpu.a}")
periksa(cpu.mem[0x2000] == 55, "tersimpan di 0x2000")
periksa(cpu.b == 0, "B habis")

# DAA sesudah 15 + 27 = 3C -> 42 (contoh klasik)
cpu = Z80()
muat(cpu, 0, bytes([0x3E, 0x15, 0xC6, 0x27, 0x27, 0x76]))
while not cpu.halted:
    cpu.langkah()
periksa(cpu.a == 0x42, f"DAA 15+27 = {cpu.a:02x}")

# DAA sesudah 99 + 99: 0x98 dgn carry -> 198 BCD
cpu = Z80()
muat(cpu, 0, bytes([0x3E, 0x99, 0xC6, 0x99, 0x27, 0x76]))
while not cpu.halted:
    cpu.langkah()
periksa(cpu.a == 0x98 and (cpu.f & 1), f"DAA 99+99 = {cpu.a:02x}")

# tumpukan: PUSH/POP + CALL/RET
cpu = Z80()
cpu.sp = 0x3000
muat(cpu, 0, bytes([
    0x21, 0x34, 0x12,  # LD HL,0x1234
    0xE5,              # PUSH HL
    0x01, 0x00, 0x00,  # LD BC,0
    0xC1,              # POP BC
    0xCD, 0x10, 0x00,  # CALL 0x0010
    0x76,              # HALT
]))
muat(cpu, 0x10, bytes([0x3E, 0x77, 0xC9]))  # LD A,0x77 / RET
while not cpu.halted:
    cpu.langkah()
periksa(((cpu.b << 8) | cpu.c) == 0x1234, "PUSH/POP HL->BC")
periksa(cpu.a == 0x77, "CALL/RET")

# LDIR: salin 5 byte
cpu = Z80()
muat(cpu, 0, bytes([
    0x21, 0x00, 0x40,  # LD HL,0x4000
    0x11, 0x00, 0x50,  # LD DE,0x5000
    0x01, 0x05, 0x00,  # LD BC,5
    0xED, 0xB0,        # LDIR
    0x76,
]))
muat(cpu, 0x4000, b"HALO!")
while not cpu.halted:
    cpu.langkah()
periksa(bytes(cpu.mem[0x5000:0x5005]) == b"HALO!", "LDIR menyalin")
periksa(((cpu.b << 8) | cpu.c) == 0, "LDIR BC habis")

# IX+d: simpan & muat
cpu = Z80()
muat(cpu, 0, bytes([
    0xDD, 0x21, 0x00, 0x60,  # LD IX,0x6000
    0x3E, 0xAB,              # LD A,0xAB
    0xDD, 0x77, 0x03,        # LD (IX+3),A
    0x3E, 0x00,              # LD A,0
    0xDD, 0x7E, 0x03,        # LD A,(IX+3)
    0x76,
]))
while not cpu.halted:
    cpu.langkah()
periksa(cpu.a == 0xAB and cpu.mem[0x6003] == 0xAB, "IX+d")

print(f"IRISAN 1 LULUS: {cek} cek")
