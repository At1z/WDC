# WdC lab 5 — kryptografia w trybie FIPS 140-3

| Program | Biblioteka | Moduł z certyfikatem |
|---|---|---|
| `go/main.go` | standardowe `crypto/*` | Go Cryptographic Module v1.0.0 — [CMVP #5247](https://csrc.nist.gov/projects/cryptographic-module-validation-program/certificate/5247) |
| `python/lab5.py` | `cryptography` 41.0.7 (pakiet z Ubuntu) | OpenSSL FIPS Provider 3.1.2 — [CMVP #4985](https://csrc.nist.gov/projects/cryptographic-module-validation-program/certificate/4985) |

Norma: [FIPS 140-3](https://csrc.nist.gov/pubs/fips/140-3/final)

## Uruchomienie

    ./setup.sh      # raz: Go 1.26.12 i provider FIPS do ~/.local/wdc-lab5, bez sudo
    ./test.sh       # budowanie i testy obu programów, także krzyżowe
    source env.sh   # tryb FIPS w bieżącej powłoce

Oba programy mają te same polecenia i formaty plików:

    out/lab5-go keygen
    out/lab5-go encrypt gcm|cbc|rsa|ecdh dane.txt out/c.bin
    out/lab5-go decrypt gcm|cbc|rsa|ecdh out/c.bin out/p.txt
    out/lab5-go hash dane.txt
    out/lab5-go sign dane.txt out/dane.sig
    out/lab5-go verify dane.txt out/dane.sig
    out/lab5-go bench
    # to samo: python3 python/lab5.py ...

## Algorytmy

- Symetryczne: AES-256-GCM, AES-256-CBC (CBC nie wykrywa modyfikacji danych)
- Asymetryczne (hybrydowo, dane szyfruje AES-GCM): RSA-3072-OAEP, ECDH P-256 + HKDF
- Skróty: SHA-256, SHA3-256
- Podpis: RSA-3072-PSS z SHA-256

## Ograniczenia

- W Pythonie HKDF (cryptography 41) jest zaimplementowany poza modułem, na HMAC z modułu.
- Certyfikat dotyczy środowisk testowanych wymienionych w Security Policy. Na innym systemie
  lub procesorze nie jest to formalnie zwalidowana konfiguracja.
- Klucze w `keys/` są zapisane bez hasła (tylko na potrzeby laboratorium).
