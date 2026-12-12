"""WdC Lab 4 - sprawdzenie wlasnosci funkcji skrotu (pytania 1-4)."""
import hashlib
import random
import statistics

from sha256 import sha256

TRIALS = 10_000
rng = random.Random(2026)  # staly seed -> powtarzalne wyniki


def hamming(a: bytes, b: bytes) -> int:
    """Liczba bitow, na ktorych roznia sie dwa ciagi tej samej dlugosci."""
    return bin(int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).count("1")


def flip_bit(message: bytes, bit: int) -> bytes:
    out = bytearray(message)
    out[bit // 8] ^= 0x80 >> (bit % 8)
    return bytes(out)


def stats(distances: list) -> str:
    mean = statistics.mean(distances)
    return (f"srednia = {mean:.2f} bitu ({mean / 256:.2%}), "
            f"odch. std = {statistics.pstdev(distances):.2f}, "
            f"min = {min(distances)}, max = {max(distances)}")


def test_length():
    print("1 i 4. Rozne dlugosci wejscia (porownanie z hashlib)")
    print(f"{'bajty':>10} {'bity skrotu':>12} {'zgodny':>7}  skrot")
    for n in (0, 1, 3, 55, 56, 63, 64, 65, 1000, 100_000, 5_000_000):
        msg = rng.randbytes(n)
        digest = sha256(msg)
        ok = digest == hashlib.sha256(msg).digest()
        print(f"{n:>10} {len(digest) * 8:>12} {'TAK' if ok else 'NIE':>7}  {digest.hex()}")


def test_bit_flip():
    print(f"\n2. Zmiana jednego losowego bitu ({TRIALS} prob)")
    msg = b"Ala ma kota"
    bit = rng.randrange(len(msg) * 8)
    changed = flip_bit(msg, bit)
    d1, d2 = sha256(msg), sha256(changed)
    print(f"przyklad: {msg!r} -> {changed!r} (bit nr {bit})")
    print(f"  {d1.hex()}\n  {d2.hex()}")
    print(f"  odleglosc Hamminga: {hamming(d1, d2)} z 256")

    distances = []
    for _ in range(TRIALS):
        msg = rng.randbytes(rng.randint(1, 200))
        changed = flip_bit(msg, rng.randrange(len(msg) * 8))
        distances.append(hamming(sha256(msg), sha256(changed)))
    print(stats(distances))


def test_different_texts():
    print(f"\n3. Dwa rozne teksty ({TRIALS} losowych par)")
    pairs = [("kot", "kos"), ("abc", "abd"), ("Ala ma kota", "Ala ma kota."),
             ("a", "Zupelnie inny, znacznie dluzszy tekst")]
    for a, b in pairs:
        print(f"{a!r} / {b!r}: {hamming(sha256(a.encode()), sha256(b.encode()))} z 256")

    distances = []
    while len(distances) < TRIALS:
        a = rng.randbytes(rng.randint(1, 200))
        b = rng.randbytes(rng.randint(1, 200))
        if a != b:
            distances.append(hamming(sha256(a), sha256(b)))
    print(stats(distances))


if __name__ == "__main__":
    test_length()
    test_bit_flip()
    test_different_texts()
