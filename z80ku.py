"""Emulator CPU Z80 lengkap (build 62).

Semua opcode dasar, CB, ED, DD/FD termasuk perilaku
tak-terdokumentasi yg diuji Fuse: flag Y/X per keluarga,
MEMPTR (WZ), register R per M1, DDCB salin-ke-register,
SLL, dan rumus flag instruksi blok. Wasit: paket uji
Fuse (tests.in/tests.expected) dan ZEXDOC.
"""

S_, Z_, Y_, H_, X_, PV_, N_, C_ = \
    0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01

PARITAS = tuple(1 if bin(i).count("1") % 2 == 0 else 0
                for i in range(256))
# flag S/Z/Y/X dari sebuah byte hasil
SZ53 = tuple(
    (S_ if v & 0x80 else 0) | (Z_ if v == 0 else 0) | (v & (Y_ | X_))
    for v in range(256))
SZ53P = tuple(SZ53[v] | (PV_ if PARITAS[v] else 0) for v in range(256))


class Memori(bytearray):
    """bytearray 64KB dgn jejak alamat tertulis (utk
    harness Fuse: 'memori berubah' = alamat yg DITULIS,
    walau nilainya sama dgn semula)."""

    def __init__(self, n):
        super().__init__(n)
        self.jejak = None

    def __setitem__(self, idx, val):
        if self.jejak is not None and isinstance(idx, int):
            self.jejak.add(idx & 0xFFFF)
        super().__setitem__(idx, val)


class Z80:
    def __init__(self):
        self.mem = Memori(65536)
        self.reset()

    def reset(self):
        self.a = self.f = 0
        self.b = self.c = self.d = self.e = self.h = self.l = 0
        self.a2 = self.f2 = self.b2 = self.c2 = 0
        self.d2 = self.e2 = self.h2 = self.l2 = 0
        self.ix = self.iy = 0
        self.sp = 0
        self.pc = 0
        self.i = 0
        self.r = 0
        self.iff1 = 0
        self.iff2 = 0
        self.im = 0
        self.halted = False
        self.wz = 0
        self.tstates = 0
        self.pfx = None  # None / 0xDD / 0xFD utk instruksi berjalan
        # kait I/O (Fuse: baca port dari antrean nilai PR)
        self.baca_port = lambda port: 0xFF
        self.tulis_port = lambda port, nilai: None

    # ---------- akses register ----------
    def _hl(self):
        if self.pfx == 0xDD:
            return self.ix
        if self.pfx == 0xFD:
            return self.iy
        return (self.h << 8) | self.l

    def _set_hl(self, v):
        if self.pfx == 0xDD:
            self.ix = v & 0xFFFF
        elif self.pfx == 0xFD:
            self.iy = v & 0xFFFF
        else:
            self.h, self.l = (v >> 8) & 0xFF, v & 0xFF

    def _pasangan(self, idx):
        """BC, DE, HL(atau IX/IY), SP."""
        if idx == 0:
            return (self.b << 8) | self.c
        if idx == 1:
            return (self.d << 8) | self.e
        if idx == 2:
            return self._hl()
        return self.sp

    def _set_pasangan(self, idx, v):
        v &= 0xFFFF
        if idx == 0:
            self.b, self.c = v >> 8, v & 0xFF
        elif idx == 1:
            self.d, self.e = v >> 8, v & 0xFF
        elif idx == 2:
            self._set_hl(v)
        else:
            self.sp = v

    def _reg(self, idx, via_hl=False):
        """Register 8-bit: B C D E H L (HL) A. via_hl=True
        berarti operand adalah (HL) — H/L asli dipakai
        walau ada prefiks."""
        if idx == 0:
            return self.b
        if idx == 1:
            return self.c
        if idx == 2:
            return self.d
        if idx == 3:
            return self.e
        if idx == 4:
            if self.pfx and not via_hl:
                return (self._hl() >> 8) & 0xFF
            return self.h
        if idx == 5:
            if self.pfx and not via_hl:
                return self._hl() & 0xFF
            return self.l
        if idx == 6:
            return self.mem[self._hl()]
        return self.a

    def _set_reg(self, idx, v, via_hl=False):
        v &= 0xFF
        if idx == 0:
            self.b = v
        elif idx == 1:
            self.c = v
        elif idx == 2:
            self.d = v
        elif idx == 3:
            self.e = v
        elif idx == 4:
            if self.pfx and not via_hl:
                cur = self._hl()
                self._set_hl((v << 8) | (cur & 0xFF))
            else:
                self.h = v
        elif idx == 5:
            if self.pfx and not via_hl:
                cur = self._hl()
                self._set_hl((cur & 0xFF00) | v)
            else:
                self.l = v
        elif idx == 6:
            self.mem[self._hl()] = v
        else:
            self.a = v

    # ---------- ambil byte/kata ----------
    def _fetch(self):
        v = self.mem[self.pc]
        self.pc = (self.pc + 1) & 0xFFFF
        self.r = (self.r & 0x80) | ((self.r + 1) & 0x7F)
        return v

    def _fetch8(self):
        v = self.mem[self.pc]
        self.pc = (self.pc + 1) & 0xFFFF
        return v

    def _fetch16(self):
        lo = self._fetch8()
        return lo | (self._fetch8() << 8)

    def _push(self, v):
        self.sp = (self.sp - 1) & 0xFFFF
        self.mem[self.sp] = (v >> 8) & 0xFF
        self.sp = (self.sp - 1) & 0xFFFF
        self.mem[self.sp] = v & 0xFF

    def _pop(self):
        lo = self.mem[self.sp]
        self.sp = (self.sp + 1) & 0xFFFF
        hi = self.mem[self.sp]
        self.sp = (self.sp + 1) & 0xFFFF
        return lo | (hi << 8)

    # ---------- ALU ----------
    def _tambah(self, val, bawa=0):
        a = self.a
        hasil16 = a + val + bawa
        hasil = hasil16 & 0xFF
        f = SZ53[hasil]
        if hasil16 > 0xFF:
            f |= C_
        if (a ^ val ^ hasil) & 0x10:
            f |= H_
        if (a ^ hasil) & (val ^ hasil) & 0x80:
            f |= PV_
        self.f = f
        self.a = hasil

    def _kurang(self, val, bawa=0, simpan=True, hanya_flag=False):
        a = self.a
        hasil16 = a - val - bawa
        hasil = hasil16 & 0xFF
        f = SZ53[hasil] | N_
        if hasil16 < 0:
            f |= C_
        if (a ^ val ^ hasil) & 0x10:
            f |= H_
        if (a ^ hasil) & (a ^ val) & 0x80:
            f |= PV_
        if hanya_flag:
            # CP: bit Y/X dari operand, bukan hasil
            f = (f & ~(Y_ | X_)) | (val & (Y_ | X_))
        self.f = f
        if simpan:
            self.a = hasil

    def _alu_a(self, op, val):
        """op 0..7: ADD ADC SUB SBC AND XOR OR CP."""
        if op == 0:
            self._tambah(val)
        elif op == 1:
            self._tambah(val, 1 if self.f & C_ else 0)
        elif op == 2:
            self._kurang(val)
        elif op == 3:
            self._kurang(val, 1 if self.f & C_ else 0)
        elif op == 4:
            self.a &= val
            self.f = SZ53P[self.a] | H_
        elif op == 5:
            self.a ^= val
            self.f = SZ53P[self.a]
        elif op == 6:
            self.a |= val
            self.f = SZ53P[self.a]
        else:
            self._kurang(val, simpan=False, hanya_flag=True)

    def _naik(self, val):
        hasil = (val + 1) & 0xFF
        f = (self.f & C_) | SZ53[hasil]
        if hasil == 0x80:
            f |= PV_
        if (hasil & 0x0F) == 0:
            f |= H_
        self.f = f
        return hasil

    def _turun(self, val):
        hasil = (val - 1) & 0xFF
        f = (self.f & C_) | SZ53[hasil] | N_
        if hasil == 0x7F:
            f |= PV_
        if (hasil & 0x0F) == 0x0F:
            f |= H_
        self.f = f
        return hasil

    def _tambah16(self, kiri, kanan, dengan_bawa=False,
                  flag_penuh=False):
        """ADD/ADC HL,rp. -> hasil. WZ = kiri + 1."""
        self.wz = (kiri + 1) & 0xFFFF
        if dengan_bawa:
            bawa = 1 if self.f & C_ else 0
            total = kiri + kanan + bawa
        else:
            total = kiri + kanan
        hasil = total & 0xFFFF
        if flag_penuh:
            f = SZ53[hasil >> 8]
            if total > 0xFFFF:
                f |= C_
            if (kiri ^ kanan ^ hasil) & 0x1000:
                f |= H_
            if (kiri ^ hasil) & (kanan ^ hasil) & 0x8000:
                f |= PV_
        else:
            f = self.f & (S_ | Z_ | PV_)
            if total > 0xFFFF:
                f |= C_
            if (kiri ^ kanan ^ hasil) & 0x1000:
                f |= H_
            f |= (hasil >> 8) & (Y_ | X_)
        self.f = f
        return hasil

    def _kurang16(self, kiri, kanan):
        """SBC HL,rp: flag penuh, WZ = kiri + 1."""
        self.wz = (kiri + 1) & 0xFFFF
        bawa = 1 if self.f & C_ else 0
        total = kiri - kanan - bawa
        hasil = total & 0xFFFF
        f = SZ53[hasil >> 8] | N_
        if total < 0:
            f |= C_
        if (kiri ^ kanan ^ hasil) & 0x1000:
            f |= H_
        if (kiri ^ hasil) & (kiri ^ kanan) & 0x8000:
            f |= PV_
        self.f = f
        return hasil

    def _daa(self):
        a = self.a
        f = self.f
        koreksi = 0
        bawa = f & C_
        if (f & H_) or (a & 0x0F) > 9:
            koreksi |= 0x06
        if bawa or a > 0x99:
            koreksi |= 0x60
            bawa = C_
        else:
            bawa = 0
        if f & N_:
            baru = (a - koreksi) & 0xFF
            h = H_ if (a ^ koreksi ^ baru) & 0x10 else 0
        else:
            baru = (a + koreksi) & 0xFF
            h = H_ if (a ^ koreksi ^ baru) & 0x10 else 0
        self.a = baru
        self.f = SZ53P[baru] | bawa | h | (f & N_)

    def _syarat(self, idx):
        """NZ Z NC C PO PE P M."""
        f = self.f
        if idx == 0:
            return not (f & Z_)
        if idx == 1:
            return bool(f & Z_)
        if idx == 2:
            return not (f & C_)
        if idx == 3:
            return bool(f & C_)
        if idx == 4:
            return not (f & PV_)
        if idx == 5:
            return bool(f & PV_)
        if idx == 6:
            return not (f & S_)
        return bool(f & S_)

    # ---------- langkah utama ----------
    def langkah(self):
        """Jalankan satu instruksi; -> tstates terpakai."""
        if self.halted:
            self.r = (self.r & 0x80) | ((self.r + 1) & 0x7F)
            self.tstates += 4
            return 4
        self.pfx = None
        self._ea = None
        op = self._fetch()
        awalan = 0
        while op in (0xDD, 0xFD):
            self.pfx = op
            awalan += 1
            op = self._fetch()
        if op == 0xCB:
            if self.pfx:
                # DDCB: handler mengembalikan timing FINAL
                t = self._eksekusi_ddcb()
                self.pfx = None
                self.tstates += t
                return t
            t = self._eksekusi_cb(self._fetch())
        elif op == 0xED:
            self.pfx = None  # prefiks terbuang utk ED
            t = self._eksekusi_ed(self._fetch()) + 4 * awalan
        else:
            t = self._eksekusi_dasar(op) + 4 * awalan
        self.pfx = None
        self.tstates += t
        return t

    def _alamat_hl(self):
        """Alamat efektif operand (HL)/(IX+d); set WZ utk
        bentuk (IX+d). Displacement diambil di sini."""
        if self.pfx:
            d = self._fetch8()
            if d >= 0x80:
                d -= 0x100
            ea = (self._hl() + d) & 0xFFFF
            self._ea = ea
            self.wz = ea
            return ea
        self._ea = None
        return self._hl()

    def _mem_hl(self):
        if self._ea is not None:
            return self.mem[self._ea]
        return self.mem[self._hl()]

    def _set_mem_hl(self, v):
        if self._ea is not None:
            self.mem[self._ea] = v & 0xFF
        else:
            self.mem[self._hl()] = v & 0xFF

    # ---------- opcode dasar ----------
    def _eksekusi_dasar(self, op):
        pfx = self.pfx
        # LD r,r'  01xxxyyy
        if 0x40 <= op < 0x80 and op != 0x76:
            dst, src = (op >> 3) & 7, op & 7
            if dst == 6 or src == 6:
                if pfx:
                    self._alamat_hl()
                    if dst == 6:
                        self._set_mem_hl(self._reg(src, via_hl=True))
                    else:
                        self._set_reg(dst, self._mem_hl(), via_hl=True)
                    return 15  # 19 total dgn prefiks di langkah()
                if dst == 6:
                    self._set_reg(6, self._reg(src))
                else:
                    self._set_reg(dst, self._reg(6))
                return 7
            self._set_reg(dst, self._reg(src))
            return 4
        # ALU A,r  10ooorrr
        if 0x80 <= op < 0xC0:
            ooo, src = (op >> 3) & 7, op & 7
            if src == 6:
                if pfx:
                    self._alamat_hl()
                    self._alu_a(ooo, self._mem_hl())
                    return 15
                self._alu_a(ooo, self._reg(6))
                return 7
            self._alu_a(ooo, self._reg(src))
            return 4
        # LD r,n / INC r / DEC r (kolom x0/x1 dgn rrr)
        if op & 0xC7 == 0x06:
            r = (op >> 3) & 7
            if r == 6:
                if pfx:
                    self._alamat_hl()
                    self._set_mem_hl(self._fetch8())
                    return 15
                self._set_reg(6, self._fetch8())
                return 10
            self._set_reg(r, self._fetch8())
            return 7
        if op & 0xC7 == 0x04:
            r = (op >> 3) & 7
            if r == 6:
                if pfx:
                    self._alamat_hl()
                    self._set_mem_hl(self._naik(self._mem_hl()))
                    return 19
                self._set_reg(6, self._naik(self._reg(6)))
                return 11
            self._set_reg(r, self._naik(self._reg(r)))
            return 4
        if op & 0xC7 == 0x05:
            r = (op >> 3) & 7
            if r == 6:
                if pfx:
                    self._alamat_hl()
                    self._set_mem_hl(self._turun(self._mem_hl()))
                    return 19
                self._set_reg(6, self._turun(self._reg(6)))
                return 11
            self._set_reg(r, self._turun(self._reg(r)))
            return 4
        # LD rp,nn / INC rp / DEC rp / ADD HL,rp
        if op & 0xCF == 0x01:
            self._set_pasangan((op >> 4) & 3, self._fetch16())
            return 10
        if op & 0xCF == 0x03:
            idx = (op >> 4) & 3
            self._set_pasangan(idx, (self._pasangan(idx) + 1) & 0xFFFF)
            return 6
        if op & 0xCF == 0x0B:
            idx = (op >> 4) & 3
            self._set_pasangan(idx, (self._pasangan(idx) - 1) & 0xFFFF)
            return 6
        if op & 0xCF == 0x09:
            idx = (op >> 4) & 3
            self._set_hl(self._tambah16(self._hl(), self._pasangan(idx)))
            return 11
        # RET cc / JP cc,nn / CALL cc,nn / ALU A,n / RST
        if op & 0xC7 == 0xC0:
            if self._syarat((op >> 3) & 7):
                self.pc = self._pop()
                self.wz = self.pc
                return 11
            return 5
        if op & 0xC7 == 0xC2:
            nn = self._fetch16()
            self.wz = nn
            if self._syarat((op >> 3) & 7):
                self.pc = nn
            return 10
        if op & 0xC7 == 0xC4:
            nn = self._fetch16()
            self.wz = nn
            if self._syarat((op >> 3) & 7):
                self._push(self.pc)
                self.pc = nn
                return 17
            return 10
        if op & 0xC7 == 0xC6:
            self._alu_a((op >> 3) & 7, self._fetch8())
            return 7
        if op & 0xC7 == 0xC7:
            vektor = op & 0x38
            self._push(self.pc)
            self.pc = vektor
            self.wz = vektor
            return 11
        # POP/PUSH rp2
        if op & 0xCF == 0xC1:
            idx = (op >> 4) & 3
            v = self._pop()
            if idx == 3:
                self.a, self.f = v >> 8, v & 0xFF
            else:
                self._set_pasangan(idx, v)
            return 10
        if op & 0xCF == 0xC5:
            idx = (op >> 4) & 3
            if idx == 3:
                v = (self.a << 8) | self.f
            else:
                v = self._pasangan(idx)
            self._push(v)
            return 11
        # sisanya: opcode tunggal
        return self._dasar_tunggal(op)

    def _dasar_tunggal(self, op):
        pfx = self.pfx
        if op == 0x00:  # NOP
            return 4
        if op == 0x08:  # EX AF,AF'
            self.a, self.a2 = self.a2, self.a
            self.f, self.f2 = self.f2, self.f
            return 4
        if op == 0x10:  # DJNZ: lompat -> WZ = target
            d = self._fetch8()
            if d >= 0x80:
                d -= 0x100
            self.b = (self.b - 1) & 0xFF
            if self.b != 0:
                self.pc = (self.pc + d) & 0xFFFF
                self.wz = self.pc
                return 13
            return 8
        if op == 0x18:  # JR: WZ = target
            d = self._fetch8()
            if d >= 0x80:
                d -= 0x100
            self.pc = (self.pc + d) & 0xFFFF
            self.wz = self.pc
            return 12
        if op in (0x20, 0x28, 0x30, 0x38):  # JR cc
            d = self._fetch8()
            if d >= 0x80:
                d -= 0x100
            idx = {0x20: 0, 0x28: 1, 0x30: 2, 0x38: 3}[op]
            if self._syarat(idx):
                self.pc = (self.pc + d) & 0xFFFF
                self.wz = self.pc
                return 12
            return 7
        if op == 0x02:  # LD (BC),A
            bc = (self.b << 8) | self.c
            self.mem[bc] = self.a
            self.wz = ((bc + 1) & 0xFF) | (self.a << 8)
            return 7
        if op == 0x12:  # LD (DE),A
            de = (self.d << 8) | self.e
            self.mem[de] = self.a
            self.wz = ((de + 1) & 0xFF) | (self.a << 8)
            return 7
        if op == 0x0A:  # LD A,(BC)
            bc = (self.b << 8) | self.c
            self.a = self.mem[bc]
            self.wz = (bc + 1) & 0xFFFF
            return 7
        if op == 0x1A:  # LD A,(DE)
            de = (self.d << 8) | self.e
            self.a = self.mem[de]
            self.wz = (de + 1) & 0xFFFF
            return 7
        if op == 0x22:  # LD (nn),HL
            nn = self._fetch16()
            hl = self._hl()
            self.mem[nn] = hl & 0xFF
            self.mem[(nn + 1) & 0xFFFF] = hl >> 8
            self.wz = (nn + 1) & 0xFFFF
            return 16
        if op == 0x2A:  # LD HL,(nn)
            nn = self._fetch16()
            self._set_hl(self.mem[nn] | (self.mem[(nn + 1) & 0xFFFF] << 8))
            self.wz = (nn + 1) & 0xFFFF
            return 16
        if op == 0x32:  # LD (nn),A: WZ = A<<8 | (nn+1) low
            nn = self._fetch16()
            self.mem[nn] = self.a
            self.wz = (self.a << 8) | ((nn + 1) & 0xFF)
            return 13
        if op == 0x3A:  # LD A,(nn)
            nn = self._fetch16()
            self.a = self.mem[nn]
            self.wz = (nn + 1) & 0xFFFF
            return 13
        if op == 0x07:  # RLCA
            bawa = (self.a >> 7) & 1
            self.a = ((self.a << 1) | bawa) & 0xFF
            self.f = (self.f & (S_ | Z_ | PV_)) | bawa \
                | (self.a & (Y_ | X_))
            return 4
        if op == 0x0F:  # RRCA
            bawa = self.a & 1
            self.a = (self.a >> 1) | (bawa << 7)
            self.f = (self.f & (S_ | Z_ | PV_)) | bawa \
                | (self.a & (Y_ | X_))
            return 4
        if op == 0x17:  # RLA
            bawa_lama = 1 if self.f & C_ else 0
            bawa = (self.a >> 7) & 1
            self.a = ((self.a << 1) | bawa_lama) & 0xFF
            self.f = (self.f & (S_ | Z_ | PV_)) | bawa \
                | (self.a & (Y_ | X_))
            return 4
        if op == 0x1F:  # RRA
            bawa_lama = 1 if self.f & C_ else 0
            bawa = self.a & 1
            self.a = (self.a >> 1) | (bawa_lama << 7)
            self.f = (self.f & (S_ | Z_ | PV_)) | bawa \
                | (self.a & (Y_ | X_))
            return 4
        if op == 0x27:  # DAA
            self._daa()
            return 4
        if op == 0x2F:  # CPL
            self.a ^= 0xFF
            self.f = (self.f & (S_ | Z_ | PV_ | C_)) | H_ | N_ \
                | (self.a & (Y_ | X_))
            return 4
        if op == 0x37:  # SCF: Y/X = (A | F lama)
            self.f = (self.f & (S_ | Z_ | PV_)) | C_ \
                | ((self.a | self.f) & (Y_ | X_))
            return 4
        if op == 0x3F:  # CCF: Y/X = (A | F lama)
            bawa_lama = C_ if self.f & C_ else 0
            self.f = (self.f & (S_ | Z_ | PV_)) \
                | (H_ if bawa_lama else 0) \
                | (0 if bawa_lama else C_) \
                | ((self.a | self.f) & (Y_ | X_))
            return 4
        if op == 0x76:  # HALT: PC tetap menunjuk HALT
            self.halted = True
            self.pc = (self.pc - 1) & 0xFFFF
            return 4
        if op == 0xC3:  # JP nn
            nn = self._fetch16()
            self.wz = nn
            self.pc = nn
            return 10
        if op == 0xC9:  # RET
            self.pc = self._pop()
            self.wz = self.pc
            return 10
        if op == 0xCD:  # CALL nn
            nn = self._fetch16()
            self.wz = nn
            self._push(self.pc)
            self.pc = nn
            return 17
        if op == 0xD3:  # OUT (n),A: WZ = A<<8 | (n+1) low
            n = self._fetch8()
            port = (self.a << 8) | n
            self.tulis_port(port, self.a)
            self.wz = (self.a << 8) | ((n + 1) & 0xFF)
            return 11
        if op == 0xDB:  # IN A,(n): WZ dari A lama
            n = self._fetch8()
            port = (self.a << 8) | n
            self.wz = (self.a << 8) | ((n + 1) & 0xFF)
            self.a = self.baca_port(port) & 0xFF
            return 11
        if op == 0xD9:  # EXX
            self.b, self.b2 = self.b2, self.b
            self.c, self.c2 = self.c2, self.c
            self.d, self.d2 = self.d2, self.d
            self.e, self.e2 = self.e2, self.e
            self.h, self.h2 = self.h2, self.h
            self.l, self.l2 = self.l2, self.l
            return 4
        if op == 0xEB:  # EX DE,HL
            d, e, h, l = self.d, self.e, self.h, self.l
            self.d, self.e = h, l
            self.h, self.l = d, e
            return 4
        if op == 0xE3:  # EX (SP),HL
            lo = self.mem[self.sp]
            hi = self.mem[(self.sp + 1) & 0xFFFF]
            hl = self._hl()
            self.mem[self.sp] = hl & 0xFF
            self.mem[(self.sp + 1) & 0xFFFF] = hl >> 8
            self._set_hl(lo | (hi << 8))
            self.wz = lo | (hi << 8)
            return 19
        if op == 0xE9:  # JP (HL): WZ tak berubah
            self.pc = self._hl()
            return 4
        if op == 0xF3:  # DI
            self.iff1 = 0
            self.iff2 = 0
            return 4
        if op == 0xFB:  # EI
            self.iff1 = 1
            self.iff2 = 1
            return 4
        if op == 0xF9:  # LD SP,HL
            self.sp = self._hl()
            return 6
        raise ValueError(f"opcode dasar tak dikenal: {op:02x}")

    # ---------- CB ----------
    def _geser(self, grup, val):
        """RLC RRC RL RR SLA SRA SLL SRL -> (hasil, bawa)."""
        if grup == 0:
            b = (val >> 7) & 1
            return ((val << 1) | b) & 0xFF, b
        if grup == 1:
            b = val & 1
            return (val >> 1) | (b << 7), b
        if grup == 2:
            b = (val >> 7) & 1
            return ((val << 1) | (1 if self.f & C_ else 0)) & 0xFF, b
        if grup == 3:
            b = val & 1
            return (val >> 1) | ((self.f & C_) << 7), b
        if grup == 4:
            return (val << 1) & 0xFF, (val >> 7) & 1
        if grup == 5:
            return (val >> 1) | (val & 0x80), val & 1
        if grup == 6:
            return ((val << 1) | 1) & 0xFF, (val >> 7) & 1
        return val >> 1, val & 1

    def _flag_geser(self, hasil, bawa):
        self.f = SZ53P[hasil] | (C_ if bawa else 0)

    def _eksekusi_cb(self, op):
        r = op & 7
        if op < 0x40:
            grup = (op >> 3) & 7
            if r == 6:
                hasil, bawa = self._geser(grup, self.mem[self._hl()])
                self.mem[self._hl()] = hasil
                self._flag_geser(hasil, bawa)
                return 15
            hasil, bawa = self._geser(grup, self._reg(r))
            self._set_reg(r, hasil)
            self._flag_geser(hasil, bawa)
            return 8
        if op < 0x80:  # BIT
            n = (op >> 3) & 7
            if r == 6:
                val = self.mem[self._hl()]
                sumber_yx = (self.wz >> 8) & 0xFF
                t = 12
            else:
                val = self._reg(r)
                sumber_yx = val
                t = 8
            bit = (val >> n) & 1
            f = (self.f & C_) | H_ | (sumber_yx & (Y_ | X_))
            if bit == 0:
                f |= Z_ | PV_
            elif n == 7:
                f |= S_
            self.f = f
            return t
        # RES / SET
        n = (op >> 3) & 7
        if op < 0xC0:
            ubah = lambda v: v & ~(1 << n)
        else:
            ubah = lambda v: v | (1 << n)
        if r == 6:
            hl = self._hl()
            self.mem[hl] = ubah(self.mem[hl])
            return 15
        self._set_reg(r, ubah(self._reg(r)))
        return 8

    def _eksekusi_ddcb(self):
        d = self._fetch8()
        if d >= 0x80:
            d -= 0x100
        ea = (self._hl() + d) & 0xFFFF
        self.wz = ea
        op = self.mem[self.pc]  # opcode TANPA fetch R
        self.pc = (self.pc + 1) & 0xFFFF
        r = op & 7
        if op < 0x40:
            grup = (op >> 3) & 7
            hasil, bawa = self._geser(grup, self.mem[ea])
            self.mem[ea] = hasil
            if r != 6:
                self._set_reg(r, hasil, via_hl=True)
            self._flag_geser(hasil, bawa)
            return 23
        if op < 0x80:  # BIT n,(IX+d): tanpa tulis
            n = (op >> 3) & 7
            val = self.mem[ea]
            bit = (val >> n) & 1
            f = (self.f & C_) | H_ | ((ea >> 8) & (Y_ | X_))
            if bit == 0:
                f |= Z_ | PV_
            elif n == 7:
                f |= S_
            self.f = f
            return 20
        n = (op >> 3) & 7
        if op < 0xC0:
            hasil = self.mem[ea] & ~(1 << n)
        else:
            hasil = self.mem[ea] | (1 << n)
        self.mem[ea] = hasil
        if r != 6:
            self._set_reg(r, hasil, via_hl=True)
        return 23

    # ---------- ED ----------
    def _eksekusi_ed(self, op):
        if op & 0xC7 == 0x40 and op < 0x80:  # IN r,(C)
            r = (op >> 3) & 7
            bc = (self.b << 8) | self.c
            val = self.baca_port(bc) & 0xFF
            if r != 6:
                self._set_reg(r, val, via_hl=True)
            self.f = (self.f & C_) | SZ53P[val]
            self.wz = (bc + 1) & 0xFFFF
            return 12
        if op & 0xC7 == 0x41 and op < 0x80:  # OUT (C),r
            r = (op >> 3) & 7
            bc = (self.b << 8) | self.c
            val = 0 if r == 6 else self._reg(r, via_hl=True)
            self.tulis_port(bc, val)
            self.wz = (bc + 1) & 0xFFFF
            return 12
        if op & 0xCF == 0x42:  # SBC HL,rp
            idx = (op >> 4) & 3
            hl = (self.h << 8) | self.l
            hasil = self._kurang16(hl, self._pasangan(idx)
                                   if idx != 2 else hl)
            self.h, self.l = hasil >> 8, hasil & 0xFF
            return 15
        if op & 0xCF == 0x4A:  # ADC HL,rp
            idx = (op >> 4) & 3
            hl = (self.h << 8) | self.l
            kanan = hl if idx == 2 else self._pasangan(idx)
            hasil = self._tambah16(hl, kanan, dengan_bawa=True,
                                   flag_penuh=True)
            self.h, self.l = hasil >> 8, hasil & 0xFF
            return 15
        if op & 0xCF == 0x43:  # LD (nn),rp
            idx = (op >> 4) & 3
            nn = self._fetch16()
            v = self._pasangan(idx)
            self.mem[nn] = v & 0xFF
            self.mem[(nn + 1) & 0xFFFF] = v >> 8
            self.wz = (nn + 1) & 0xFFFF
            return 20
        if op & 0xCF == 0x4B:  # LD rp,(nn)
            idx = (op >> 4) & 3
            nn = self._fetch16()
            self._set_pasangan(idx, self.mem[nn]
                               | (self.mem[(nn + 1) & 0xFFFF] << 8))
            self.wz = (nn + 1) & 0xFFFF
            return 20
        if op & 0xC7 == 0x44:  # NEG
            lama = self.a
            hasil = (-lama) & 0xFF
            f = SZ53[hasil] | N_
            if lama != 0:
                f |= C_
            if lama & 0x0F:
                f |= H_
            if lama == 0x80:
                f |= PV_
            self.f = f
            self.a = hasil
            return 8
        if op & 0xC7 == 0x45:  # RETN / RETI (0x4D)
            self.pc = self._pop()
            self.wz = self.pc
            self.iff1 = self.iff2
            return 14
        if op & 0xC7 == 0x46:  # IM
            mode = (op >> 3) & 7
            self.im = (0, 0, 1, 2, 0, 0, 1, 2)[mode]
            return 8
        if op == 0x47:  # LD I,A
            self.i = self.a
            return 9
        if op == 0x4F:  # LD R,A
            self.r = self.a
            return 9
        if op == 0x57:  # LD A,I
            self.a = self.i
            self.f = (self.f & C_) | SZ53[self.a] \
                | (PV_ if self.iff2 else 0)
            return 9
        if op == 0x5F:  # LD A,R
            self.a = self.r
            self.f = (self.f & C_) | SZ53[self.a] \
                | (PV_ if self.iff2 else 0)
            return 9
        if op in (0x67, 0x6F):  # RRD / RLD
            hl = (self.h << 8) | self.l
            m = self.mem[hl]
            if op == 0x67:
                baru_a = (self.a & 0xF0) | (m & 0x0F)
                baru_m = ((m >> 4) | ((self.a & 0x0F) << 4)) & 0xFF
            else:
                baru_a = (self.a & 0xF0) | (m >> 4)
                baru_m = ((m << 4) | (self.a & 0x0F)) & 0xFF
            self.a = baru_a
            self.mem[hl] = baru_m
            self.f = (self.f & C_) | SZ53P[self.a]
            self.wz = (hl + 1) & 0xFFFF
            return 18
        if op in (0xA0, 0xA1, 0xA2, 0xA3, 0xA8, 0xA9, 0xAA, 0xAB,
                  0xB0, 0xB1, 0xB2, 0xB3, 0xB8, 0xB9, 0xBA, 0xBB):
            return self._ed_blok(op)
        return 8  # ED tak dikenal = NOP

    # ---------- ED blok ----------
    def _flag_blok_pindah(self, jumlah):
        """Y/X LDI/LDD: dari bit 1 & 3 dari (A + byte)."""
        f = self.f & (S_ | Z_ | C_)
        if jumlah & 0x02:
            f |= Y_
        if jumlah & 0x08:
            f |= X_
        bc = (self.b << 8) | self.c
        if bc != 0:
            f |= PV_
        self.f = f

    def _ed_blok(self, op):
        hl = (self.h << 8) | self.l
        de = (self.d << 8) | self.e
        bc = (self.b << 8) | self.c
        ulang = op >= 0xB0
        if op in (0xA0, 0xB0, 0xA8, 0xB8):  # LDI/LDIR/LDD/LDDR
            val = self.mem[hl]
            self.mem[de] = val
            arah = -1 if op in (0xA8, 0xB8) else 1
            hl = (hl + arah) & 0xFFFF
            de = (de + arah) & 0xFFFF
            bc = (bc - 1) & 0xFFFF
            self.h, self.l = hl >> 8, hl & 0xFF
            self.d, self.e = de >> 8, de & 0xFF
            self.b, self.c = bc >> 8, bc & 0xFF
            self._flag_blok_pindah(self.a + val)
            if ulang and bc != 0:
                # jalur ulang: WZ = alamat byte opcode ED
                self.wz = (self.pc - 1) & 0xFFFF
                self.pc = (self.pc - 2) & 0xFFFF
                return 21
            return 16
        if op in (0xA1, 0xB1, 0xA9, 0xB9):  # CPI/CPIR/CPD/CPDR
            val = self.mem[hl]
            a = self.a
            selisih = (a - val) & 0xFF
            f = (self.f & C_) | N_
            if selisih & 0x80:
                f |= S_
            if selisih == 0:
                f |= Z_
            if (a ^ val ^ selisih) & 0x10:
                f |= H_
            sisa = (selisih - (1 if f & H_ else 0)) & 0xFF
            if sisa & 0x02:
                f |= Y_
            if sisa & 0x08:
                f |= X_
            arah = -1 if op in (0xA9, 0xB9) else 1
            hl = (hl + arah) & 0xFFFF
            bc = (bc - 1) & 0xFFFF
            self.h, self.l = hl >> 8, hl & 0xFF
            self.b, self.c = bc >> 8, bc & 0xFF
            if bc != 0:
                f |= PV_
            self.f = f
            # CPI: WZ += 1; CPD: WZ -= 1 (per eksekusi)
            self.wz = (self.wz + (-1 if op in (0xA9, 0xB9)
                                  else 1)) & 0xFFFF
            if ulang and bc != 0 and not (f & Z_):
                self.wz = (self.pc - 1) & 0xFFFF
                self.pc = (self.pc - 2) & 0xFFFF
                return 21
            return 16
        if op in (0xA2, 0xB2, 0xAA, 0xBA):  # INI/INIR/IND/INDR
            turun = op in (0xAA, 0xBA)
            b_before = self.b
            val = self.baca_port(bc) & 0xFF
            self.mem[hl] = val
            hl = (hl + (-1 if turun else 1)) & 0xFFFF
            self.h, self.l = hl >> 8, hl & 0xFF
            b_baru = (b_before - 1) & 0xFF
            self.b = b_baru
            # WZ: byte tinggi B SEBELUM turun; byte rendah
            # C+1 (naik) / C-1 (turun)
            self.wz = (b_before << 8) | ((self.c - 1) & 0xFF) \
                if turun else (b_before << 8) | ((self.c + 1) & 0xFF)
            k = val + ((self.c - 1) & 0xFF) if turun \
                else val + ((self.c + 1) & 0xFF)
            f = SZ53[b_baru]
            if val & 0x80:
                f |= N_
            if k > 0xFF:
                f |= H_ | C_
            if PARITAS[(k & 7) ^ b_baru]:
                f |= PV_
            self.f = f
            if ulang and b_baru != 0:
                # INI/IND berulang: WZ tetap rumus eksekusi
                # terakhir (beda dari LDI/CPI — terbukti
                # oleh uji edb2_1/edba_1)
                self.pc = (self.pc - 2) & 0xFFFF
                return 21
            return 16
        if op in (0xA3, 0xB3, 0xAB, 0xBB):  # OUTI/OTIR/OUTD/OTDR
            turun = op in (0xAB, 0xBB)
            val = self.mem[hl]
            b_baru = (self.b - 1) & 0xFF
            self.b = b_baru
            port = (b_baru << 8) | self.c
            self.tulis_port(port, val)
            hl = (hl + (-1 if turun else 1)) & 0xFFFF
            self.h, self.l = hl >> 8, hl & 0xFF
            # rumus flag memakai L dari HL SESUDAH berubah
            k = val + (hl & 0xFF)
            # WZ: naik = port + 1; turun = port - 1
            self.wz = (port - 1) & 0xFFFF if turun \
                else (port + 1) & 0xFFFF
            f = SZ53[b_baru]
            if val & 0x80:
                f |= N_
            if k > 0xFF:
                f |= H_ | C_
            if PARITAS[(k & 7) ^ b_baru]:
                f |= PV_
            self.f = f
            if ulang and b_baru != 0:
                self.pc = (self.pc - 2) & 0xFFFF
                return 21
            return 16
        return 8
