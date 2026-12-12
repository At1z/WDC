"""WdC Lab 3 - wlasna implementacja RSA (czesc 1).

Alfabet: ASCII (128 znakow). Bloki po 10 znakow, blok -> liczba w systemie
o podstawie 128 (m < 128**10 = 2**70), co jest zawsze mniejsze od n (2048 bitow).
"""
import math
import secrets
import sys

BLOCK = 10
BASE = 128  # pelna tablica ASCII
PAD_CHAR = "\0"  # znak dopelniajacy ostatni blok (nie wystepuje w tekscie)

SMALL_PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71]


# ---------- liczby pierwsze i klucze ----------
def is_prime(n: int, rounds: int = 40) -> bool:
    """Test Millera-Rabina."""
    if n < 2:
        return False
    for p in SMALL_PRIMES:
        if n == p:
            return True
        if n % p == 0:
            return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def gen_prime(bits: int) -> int:
    """Losowa liczba pierwsza o dokladnie `bits` bitach."""
    while True:
        c = secrets.randbits(bits) | (1 << (bits - 1)) | (1 << (bits - 2)) | 1
        if is_prime(c):
            return c


def egcd(a: int, b: int):
    if b == 0:
        return a, 1, 0
    g, x, y = egcd(b, a % b)
    return g, y, x - (a // b) * y


def modinv(a: int, m: int) -> int:
    g, x, _ = egcd(a, m)
    if g != 1:
        raise ValueError("brak odwrotnosci modulo")
    return x % m


def generate_keys(bits: int = 2048, e: int = 65537):
    """Zwraca ((n, e), (n, d), (p, q)). Dwa pierwsze po bits//2 bitow -> n ma `bits` bitow."""
    while True:
        p = gen_prime(bits // 2)
        q = gen_prime(bits // 2)
        if p == q:
            continue
        n = p * q
        if n.bit_length() != bits:
            continue
        phi = (p - 1) * (q - 1)
        if math.gcd(e, phi) != 1:
            continue
        d = modinv(e, phi)
        return (n, e), (n, d), (p, q)


# ---------- kodowanie tekstu ----------
def split_blocks(text: str, size: int = BLOCK):
    """Dzieli tekst na bloki po `size` znakow, ostatni dopelnia PAD_CHAR."""
    blocks = [text[i:i + size] for i in range(0, len(text), size)]
    if blocks and len(blocks[-1]) < size:
        blocks[-1] = blocks[-1].ljust(size, PAD_CHAR)
    return blocks


def block_to_int(block: str) -> int:
    m = 0
    for ch in block:
        code = ord(ch)
        if code >= BASE:
            raise ValueError(f"znak {ch!r} spoza ASCII")
        m = m * BASE + code
    return m


def int_to_block(m: int, size: int = BLOCK) -> str:
    chars = []
    for _ in range(size):
        m, r = divmod(m, BASE)
        chars.append(chr(r))
    return "".join(reversed(chars))


# ---------- RSA ----------
def encrypt_int(m: int, pub) -> int:
    n, e = pub
    return pow(m, e, n)


def decrypt_int(c: int, priv) -> int:
    n, d = priv
    return pow(c, d, n)


def encrypt_blocks(blocks, pub):
    return [encrypt_int(block_to_int(b), pub) for b in blocks]


def decrypt_blocks(cipher, priv):
    return [int_to_block(decrypt_int(c, priv)) for c in cipher]


def main(path: str):
    with open(path, encoding="ascii") as f:
        text = f.read()

    print("[1] wczytano %d znakow z %s" % (len(text), path))
    blocks = split_blocks(text)
    print("[2] podzielono na %d blokow po %d znakow" % (len(blocks), BLOCK))
    nums = [block_to_int(b) for b in blocks]
    print("[3] bloki -> liczby (baza %d), max m = %d (%d bitow)" % (BASE, max(nums), max(nums).bit_length()))

    pub, priv, _ = generate_keys(2048)
    print("[4] klucz: n ma %d bitow, e = %d" % (pub[0].bit_length(), pub[1]))

    cipher = [encrypt_int(m, pub) for m in nums]
    print("[5] zaszyfrowano %d blokow" % len(cipher))

    plain_nums = [decrypt_int(c, priv) for c in cipher]
    plain_blocks = [int_to_block(m) for m in plain_nums]
    print("[6] odszyfrowano %d blokow" % len(plain_blocks))

    ok = 0
    for i, (a, b) in enumerate(zip(blocks, plain_blocks)):
        if a == b:
            ok += 1
        else:
            print("   blok %d NIEZGODNY: %r != %r" % (i, a, b))
    print("[7] zgodnych blokow: %d/%d" % (ok, len(blocks)))
    restored = "".join(plain_blocks).rstrip(PAD_CHAR)
    print("    caly tekst zgodny:", restored == text)
    return 0 if ok == len(blocks) and restored == text else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "message.txt"))
