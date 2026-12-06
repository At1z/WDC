"""Lab 2 (WdC): szyfr Vernama z generatorem BBS + testy NIST.
Tylko biblioteka standardowa. Uruchomienie: python3 bbs_lab.py
"""
import math
import random
import secrets

BITY_P = 512          # dlugosc p i q w bitach
N_STRUMIENI = 30
DLUGOSC = 100_000     # bitow w strumieniu
ALFA = 0.01           # prog zaliczenia testu


# ---------- liczby pierwsze ----------
def czy_pierwsza(n, k=40):
    """Test Millera-Rabina."""
    if n < 2:
        return False
    for m in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29):
        if n % m == 0:
            return n == m
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for _ in range(k):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def losowa_pierwsza(bity):
    """Losowa liczba pierwsza p o zadanej dlugosci, p = 3 (mod 4)."""
    while True:
        p = secrets.randbits(bity) | (1 << (bity - 1)) | 3  # najwyzszy bit + koncowka ...11
        if czy_pierwsza(p):
            return p


# ---------- generator BBS ----------
def bbs(n, s, ile_bitow):
    """Zwraca liste bitow Z(1..ile_bitow)."""
    x = pow(s, 2, n)               # X(0) = s^2 mod n
    bity = []
    for _ in range(ile_bitow):
        x = pow(x, 2, n)           # X(i) = X(i-1)^2 mod n
        bity.append(x % 2)         # Z(i) = X(i) mod 2
    return bity


def losowe_ziarno(n):
    while True:
        s = secrets.randbelow(n - 2) + 1   # s z [1, n-1]
        if math.gcd(s, n) == 1:
            return s


# ---------- tekst <-> bity, Vernam ----------
def tekst_na_bity(tekst):
    return [int(b) for bajt in tekst.encode("utf-8") for b in format(bajt, "08b")]


def bity_na_tekst(bity):
    bajty = bytes(int("".join(map(str, bity[i:i + 8])), 2) for i in range(0, len(bity), 8))
    return bajty.decode("utf-8")


def xor(a, b):
    return [x ^ y for x, y in zip(a, b)]


# ---------- funkcje pomocnicze do p-value ----------
def igamc(a, x):
    """Gorna regularyzowana niepelna funkcja gamma Q(a, x)."""
    if x <= 0:
        return 1.0
    if x < a + 1:  # szereg dla P, potem Q = 1 - P
        term = total = 1.0 / a
        ap = a
        for _ in range(1000):
            ap += 1
            term *= x / ap
            total += term
            if abs(term) < abs(total) * 1e-15:
                break
        return 1.0 - total * math.exp(-x + a * math.log(x) - math.lgamma(a))
    # ulamek lancuchowy (Lentz)
    tiny = 1e-300
    b = x + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h


# ---------- testy NIST (zwracaja liste p-value) ----------
def test_monobit(bity):
    n = len(bity)
    s = sum(2 * b - 1 for b in bity)
    return [math.erfc(abs(s) / math.sqrt(n) / math.sqrt(2))]


def test_blokowy(bity, M=128):
    N = len(bity) // M
    chi = 0.0
    for i in range(N):
        pi = sum(bity[i * M:(i + 1) * M]) / M
        chi += (pi - 0.5) ** 2
    chi *= 4 * M
    return [igamc(N / 2, chi / 2)]


def test_serii(bity):
    n = len(bity)
    pi = sum(bity) / n
    if abs(pi - 0.5) >= 2 / math.sqrt(n):
        return [0.0]
    v = 1 + sum(bity[i] != bity[i + 1] for i in range(n - 1))
    return [math.erfc(abs(v - 2 * n * pi * (1 - pi)) / (2 * math.sqrt(2 * n) * pi * (1 - pi)))]


def test_najdluzszej_serii(bity, M=128):
    # parametry NIST dla M = 128: K = 5
    pi = [0.1174, 0.2430, 0.2493, 0.1752, 0.1027, 0.1124]
    N = len(bity) // M
    v = [0] * 6
    for i in range(N):
        blok = bity[i * M:(i + 1) * M]
        maks = akt = 0
        for b in blok:
            akt = akt + 1 if b == 1 else 0
            maks = max(maks, akt)
        v[min(max(maks, 4), 9) - 4] += 1   # klasy: <=4, 5, 6, 7, 8, >=9
    chi = sum((v[i] - N * pi[i]) ** 2 / (N * pi[i]) for i in range(6))
    return [igamc(5 / 2, chi / 2)]


def test_seryjny(bity, m=2):
    n = len(bity)

    def psi2(m):
        if m == 0:
            return 0.0
        rozszerzone = bity + bity[:m - 1]
        licznik = {}
        for i in range(n):
            wzor = tuple(rozszerzone[i:i + m])
            licznik[wzor] = licznik.get(wzor, 0) + 1
        # uwzgledniamy tez wzorce, ktore nie wystapily (dodaja 0)
        return (2 ** m / n) * sum(c * c for c in licznik.values()) - n

    d1 = psi2(m) - psi2(m - 1)
    d2 = psi2(m) - 2 * psi2(m - 1) + psi2(m - 2)
    return [igamc(2 ** (m - 2), d1 / 2), igamc(2 ** (m - 3), d2 / 2)]


TESTY = [
    ("Monobit", test_monobit),
    ("Blokowy", test_blokowy),
    ("Serii", test_serii),
    ("NajdlSeria", test_najdluzszej_serii),
    ("Seryjny", test_seryjny),
]


# ---------- program glowny ----------
def main():
    out = []

    def pisz(linia=""):
        print(linia)
        out.append(linia)

    # parametry BBS
    p = losowa_pierwsza(BITY_P)
    q = losowa_pierwsza(BITY_P)
    while q == p:
        q = losowa_pierwsza(BITY_P)
    n = p * q
    pisz("=== Parametry BBS ===")
    pisz(f"p = {p}")
    pisz(f"q = {q}")
    pisz(f"n = {n}")
    pisz(f"dlugosc p = {p.bit_length()} bitow, q = {q.bit_length()} bitow, n = {n.bit_length()} bitow")
    pisz(f"p mod 4 = {p % 4}, q mod 4 = {q % 4}")

    # --- Vernam ---
    with open("wiadomosc.txt", encoding="utf-8") as f:
        tekst = f.read()
    m_bity = tekst_na_bity(tekst)
    s = losowe_ziarno(n)
    klucz = bbs(n, s, len(m_bity))
    szyfr = xor(m_bity, klucz)
    odszyfr = bity_na_tekst(xor(szyfr, klucz))
    pisz()
    pisz("=== Szyfr Vernama + BBS ===")
    pisz(f"Tekst jawny: {tekst!r}")
    pisz(f"Dlugosc tekstu: {len(m_bity)} bitow")
    pisz(f"Ziarno s = {s}")
    pisz(f"Fragment klucza (64 bity):     {''.join(map(str, klucz[:64]))}")
    pisz(f"Fragment szyfrogramu (64 bity): {''.join(map(str, szyfr[:64]))}")
    pisz(f"Odszyfrowany tekst: {odszyfr!r}")
    pisz(f"Zgodnosc z oryginalem: {'TAK' if odszyfr == tekst else 'NIE'}")

    # --- testy ---
    pisz()
    pisz(f"=== Testy NIST: {N_STRUMIENI} strumieni po {DLUGOSC} bitow, prog p-value >= {ALFA} ===")
    pisz("Nr  ziarno(poczatek)  " + "  ".join(f"{nazwa:>18}" for nazwa, _ in TESTY))
    zaliczone = {nazwa: 0 for nazwa, _ in TESTY}
    for nr in range(1, N_STRUMIENI + 1):
        ziarno = losowe_ziarno(n)
        strumien = bbs(n, ziarno, DLUGOSC)
        komorki = []
        for nazwa, test in TESTY:
            pv = test(strumien)
            ok = all(x >= ALFA for x in pv)
            zaliczone[nazwa] += ok
            komorki.append(f"{min(pv):.4f} {'PASS' if ok else 'FAIL'}".rjust(18))
        pisz(f"{nr:>2}  {str(ziarno)[:12]:>16}  " + "  ".join(komorki))

    pisz()
    pisz("=== Podsumowanie (% strumieni zaliczonych) ===")
    for nazwa, _ in TESTY:
        pisz(f"{nazwa:<12} {zaliczone[nazwa]}/{N_STRUMIENI} = {100 * zaliczone[nazwa] / N_STRUMIENI:.1f}%")

    with open("wyniki.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
