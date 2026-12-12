"""Przyklady do pytan ze sprawozdania (maly klucz, zeby liczby byly czytelne)."""
import math
from rsa import *

# --- e ---
pub, priv, (p, q) = generate_keys(64)
n, e = pub
print("e=65537 = 2^16+1 = %s, bity ustawione: %d (17 mnozen przy potegowaniu)" % (bin(65537), bin(65537).count("1")))
print("gcd(e, phi) =", math.gcd(e, (p - 1) * (q - 1)))

# --- m >= n ---
print("\n== m >= n ==  n =", n)
for m in (n - 1, n, n + 5, n + 123456):
    c = encrypt_int(m, pub)
    back = decrypt_int(c, priv)
    print("m=%d  c=%d  odszyfrowane=%d  zgodne=%s  (m mod n = %d)" % (m, c, back, back == m, m % n))

# --- identyczne bloki ---
pub2, priv2, _ = generate_keys(2048)
b = "TESTTEST!"
c1, c2 = encrypt_blocks([b, b], pub2)
print("\n== identyczne bloki ==\nc1 == c2:", c1 == c2, "\nc1 =", hex(c1)[:60], "...")
