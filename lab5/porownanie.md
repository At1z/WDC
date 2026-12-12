# Porównanie bibliotek

## Łatwość użycia
- **Go:** nic nie trzeba instalować poza samym Go, tryb FIPS włącza zmienna `GOFIPS140=v1.0.0`.
  Jeden plik wykonywalny. Więcej kodu ręcznie (PKCS#7, PEM, obsługa błędów): 279 linii.
- **Python:** krótszy kod (230 linii, padding i PEM gotowe), ale konfiguracja trudniejsza:
  trzeba zbudować provider OpenSSL 3.1.2, wykonać `fipsinstall` i ustawić `OPENSSL_CONF`.
  Gotowa paczka z `pip` ma własny OpenSSL bez FIPS. Losowość z modułu wymaga wywołania
  `RAND_bytes` przez `ctypes`.

## Dokumentacja
- **Go:** [pkg.go.dev/crypto](https://pkg.go.dev/crypto) i [opis FIPS 140-3](https://go.dev/doc/security/fips140)
  w jednym miejscu; zwięzła, mało przykładów dla trybu FIPS.
- **Python:** [cryptography.io](https://cryptography.io/) ma dużo przykładów, ale o FIPS mało;
  tryb FIPS opisuje osobno dokumentacja OpenSSL.

## Szybkość
i5-1135G7, Ubuntu 24.04.5; dane 16 MiB, operacje asymetryczne na 32 bajtach; pomiar ok. 1 s.

| Operacja | Go | Python | Jednostka |
|---|---:|---:|---|
| AES-GCM szyfrowanie / deszyfrowanie | 3369 / 3262 | 890 / 586 | MiB/s |
| AES-CBC szyfrowanie / deszyfrowanie | 746 / 1191 | 454 / 624 | MiB/s |
| SHA-256 | 1492 | 1552 | MiB/s |
| SHA3-256 | 329 | 405 | MiB/s |
| RSA-OAEP szyfrowanie / deszyfrowanie | 5439 / 402 | 14700 / 1201 | op/s |
| ECDH szyfrowanie / deszyfrowanie | 11153 / 16128 | 4707 / 6355 | op/s |
| RSA-PSS podpis / weryfikacja | 377 / 5411 | 1314 / 19696 | op/s |

- AES: szybsze Go. W Pythonie mierzony jest też koszt kopiowania dużych buforów przez wrapper.
- RSA: OpenSSL (Python) około 3 razy szybszy.
- ECDH: szybsze Go; w Pythonie dochodzi narzut obiektów i HKDF poza modułem.
- Skróty: podobnie.

## Certyfikacje FIPS

| | Go Cryptographic Module | OpenSSL FIPS Provider |
|---|---|---|
| Certyfikat | [#5247](https://csrc.nist.gov/projects/cryptographic-module-validation-program/certificate/5247) | [#4985](https://csrc.nist.gov/projects/cryptographic-module-validation-program/certificate/4985) |
| Norma / poziom | FIPS 140-3, Level 1 | FIPS 140-3, Level 1 |
| Ważny do | 26.04.2031 | 10.03.2030 |
| Wersja | v1.0.0 | 3.1.2 |

Certyfikat ma moduł kryptograficzny, a nie język ani wrapper (`cryptography` sama nie jest certyfikowana).
