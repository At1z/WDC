// Lab 5 - biblioteka 1: standardowe crypto/* na Go Cryptographic Module v1.0.0 (CMVP #5247).
package main

import (
	"bytes"
	"crypto"
	"crypto/aes"
	"crypto/cipher"
	"crypto/ecdh"
	"crypto/ecdsa"
	"crypto/fips140"
	"crypto/hkdf"
	"crypto/rand"
	"crypto/rsa"
	"crypto/sha256"
	"crypto/sha3"
	"crypto/x509"
	"encoding/pem"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"time"
)

const keyDir = "keys"

func check(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, "błąd:", err)
		os.Exit(1)
	}
}

func must[T any](v T, err error) T { check(err); return v }

func random(n int) []byte {
	b := make([]byte, n)
	must(rand.Read(b)) // w trybie FIPS: DRBG z modułu
	return b
}

// ---------- klucze ----------

func savePEM(name, typ string, der []byte) {
	check(os.WriteFile(filepath.Join(keyDir, name), pem.EncodeToMemory(&pem.Block{Type: typ, Bytes: der}), 0o600))
}

func readPEM(name string) []byte {
	block, _ := pem.Decode(must(os.ReadFile(filepath.Join(keyDir, name))))
	if block == nil {
		check(fmt.Errorf("%s: to nie jest PEM", name))
	}
	return block.Bytes
}

func savePair(name string, priv, pub any) {
	savePEM(name+"_priv.pem", "PRIVATE KEY", must(x509.MarshalPKCS8PrivateKey(priv)))
	savePEM(name+"_pub.pem", "PUBLIC KEY", must(x509.MarshalPKIXPublicKey(pub)))
}

func loadPriv(name string) any { return must(x509.ParsePKCS8PrivateKey(readPEM(name + "_priv.pem"))) }
func loadPub(name string) any  { return must(x509.ParsePKIXPublicKey(readPEM(name + "_pub.pem"))) }
func loadAES() []byte          { return must(os.ReadFile(filepath.Join(keyDir, "aes.key"))) }

func keygen() {
	check(os.MkdirAll(keyDir, 0o700))
	check(os.WriteFile(filepath.Join(keyDir, "aes.key"), random(32), 0o600))
	for _, name := range []string{"rsa", "sig"} { // osobne pary do szyfrowania i podpisu
		k := must(rsa.GenerateKey(rand.Reader, 3072))
		savePair(name, k, &k.PublicKey)
	}
	e := must(ecdh.P256().GenerateKey(rand.Reader))
	savePair("ec", e, e.PublicKey())
}

// ---------- symetryczne ----------

// format: nonce(12) || szyfrogram || tag(16)
func gcmEnc(key, data []byte) []byte {
	g := must(cipher.NewGCMWithRandomNonce(must(aes.NewCipher(key))))
	return g.Seal(nil, nil, data, nil)
}

func gcmDec(key, blob []byte) ([]byte, error) {
	g := must(cipher.NewGCMWithRandomNonce(must(aes.NewCipher(key))))
	return g.Open(nil, nil, blob, nil)
}

// format: iv(16) || szyfrogram (PKCS#7). CBC nie chroni integralności.
func cbcEnc(key, data []byte) []byte {
	pad := aes.BlockSize - len(data)%aes.BlockSize
	p := append(bytes.Clone(data), bytes.Repeat([]byte{byte(pad)}, pad)...)
	out := append(random(aes.BlockSize), make([]byte, len(p))...)
	cipher.NewCBCEncrypter(must(aes.NewCipher(key)), out[:16]).CryptBlocks(out[16:], p)
	return out
}

func cbcDec(key, blob []byte) ([]byte, error) {
	if len(blob) < 32 || len(blob)%16 != 0 {
		return nil, errors.New("zła długość szyfrogramu")
	}
	p := make([]byte, len(blob)-16)
	cipher.NewCBCDecrypter(must(aes.NewCipher(key)), blob[:16]).CryptBlocks(p, blob[16:])
	pad := int(p[len(p)-1])
	if pad < 1 || pad > 16 || !bytes.Equal(p[len(p)-pad:], bytes.Repeat([]byte{byte(pad)}, pad)) {
		return nil, errors.New("zły padding")
	}
	return p[:len(p)-pad], nil
}

// ---------- asymetryczne (hybrydowo, żeby działało dla dowolnego pliku) ----------

// format: RSA-OAEP(klucz AES)(384) || GCM(dane)
func rsaEnc(pub *rsa.PublicKey, data []byte) []byte {
	k := random(32)
	wrapped := must(rsa.EncryptOAEP(sha256.New(), rand.Reader, pub, k, nil))
	return append(wrapped, gcmEnc(k, data)...)
}

func rsaDec(priv *rsa.PrivateKey, blob []byte) ([]byte, error) {
	n := priv.Size()
	if len(blob) < n {
		return nil, errors.New("za krótki szyfrogram")
	}
	k, err := rsa.DecryptOAEP(sha256.New(), nil, priv, blob[:n], nil)
	if err != nil {
		return nil, err
	}
	return gcmDec(k, blob[n:])
}

func derive(shared []byte) []byte {
	return must(hkdf.Key(sha256.New, shared, nil, "wdc-lab5 ecdh", 32))
}

// format: efemeryczny klucz publiczny(65) || GCM(dane)
func ecEnc(pub *ecdh.PublicKey, data []byte) []byte {
	eph := must(ecdh.P256().GenerateKey(rand.Reader))
	k := derive(must(eph.ECDH(pub)))
	return append(eph.PublicKey().Bytes(), gcmEnc(k, data)...)
}

func ecDec(priv *ecdh.PrivateKey, blob []byte) ([]byte, error) {
	if len(blob) < 65 {
		return nil, errors.New("za krótki szyfrogram")
	}
	eph, err := ecdh.P256().NewPublicKey(blob[:65])
	if err != nil {
		return nil, err
	}
	shared, err := priv.ECDH(eph)
	if err != nil {
		return nil, err
	}
	return gcmDec(derive(shared), blob[65:])
}

func ecPriv() *ecdh.PrivateKey {
	return must(loadPriv("ec").(*ecdsa.PrivateKey).ECDH()) // x509 zwraca klucz EC jako ecdsa
}
func ecPub() *ecdh.PublicKey { return must(loadPub("ec").(*ecdsa.PublicKey).ECDH()) }

// ---------- podpis RSA-PSS / SHA-256 ----------

var pss = &rsa.PSSOptions{SaltLength: rsa.PSSSaltLengthEqualsHash, Hash: crypto.SHA256}

func sign(priv *rsa.PrivateKey, data []byte) []byte {
	h := sha256.Sum256(data)
	return must(rsa.SignPSS(rand.Reader, priv, crypto.SHA256, h[:], pss))
}

func verify(pub *rsa.PublicKey, data, sig []byte) error {
	h := sha256.Sum256(data)
	return rsa.VerifyPSS(pub, crypto.SHA256, h[:], sig, pss)
}

// ---------- pomiary ----------

func measure(f func()) float64 { // operacje na sekundę
	start, n := time.Now(), 0
	for time.Since(start) < time.Second {
		f()
		n++
	}
	return float64(n) / time.Since(start).Seconds()
}

func bench() {
	const mib = 16
	data, key, small := random(mib<<20), random(32), random(32)
	g, c := gcmEnc(key, data), cbcEnc(key, data)
	bulk := func(name string, f func()) { fmt.Printf("%-18s %9.0f MiB/s\n", name, measure(f)*mib) }
	op := func(name string, f func()) { fmt.Printf("%-18s %9.0f op/s\n", name, measure(f)) }

	bulk("AES-GCM szyfr.", func() { gcmEnc(key, data) })
	bulk("AES-GCM deszyfr.", func() { must(gcmDec(key, g)) })
	bulk("AES-CBC szyfr.", func() { cbcEnc(key, data) })
	bulk("AES-CBC deszyfr.", func() { must(cbcDec(key, c)) })
	bulk("SHA-256", func() { sha256.Sum256(data) })
	bulk("SHA3-256", func() { sha3.Sum256(data) })

	rk, sk := loadPriv("rsa").(*rsa.PrivateKey), loadPriv("sig").(*rsa.PrivateKey)
	ek, ep := ecPriv(), ecPub()
	r, e, s := rsaEnc(&rk.PublicKey, small), ecEnc(ep, small), sign(sk, small)
	op("RSA-OAEP szyfr.", func() { rsaEnc(&rk.PublicKey, small) })
	op("RSA-OAEP deszyfr.", func() { must(rsaDec(rk, r)) })
	op("ECDH szyfr.", func() { ecEnc(ep, small) })
	op("ECDH deszyfr.", func() { must(ecDec(ek, e)) })
	op("RSA-PSS podpis", func() { sign(sk, small) })
	op("RSA-PSS weryf.", func() { check(verify(&sk.PublicKey, small, s)) })
}

const usage = `użycie:
  keygen
  encrypt|decrypt gcm|cbc|rsa|ecdh WEJŚCIE WYJŚCIE
  hash PLIK
  sign PLIK PODPIS
  verify PLIK PODPIS
  bench`

func main() {
	if !fips140.Enabled() {
		check(errors.New("tryb FIPS 140-3 jest wyłączony (zbuduj z GOFIPS140=v1.0.0)"))
	}
	a := os.Args[1:]
	need := map[string]int{"keygen": 1, "encrypt": 4, "decrypt": 4, "hash": 2, "sign": 3, "verify": 3, "bench": 1}
	if len(a) == 0 || need[a[0]] != len(a) {
		check(errors.New(usage))
	}
	switch a[0] {
	case "keygen":
		keygen()
	case "encrypt":
		data := must(os.ReadFile(a[2]))
		var out []byte
		switch a[1] {
		case "gcm":
			out = gcmEnc(loadAES(), data)
		case "cbc":
			out = cbcEnc(loadAES(), data)
		case "rsa":
			out = rsaEnc(loadPub("rsa").(*rsa.PublicKey), data)
		case "ecdh":
			out = ecEnc(ecPub(), data)
		default:
			check(errors.New(usage))
		}
		check(os.WriteFile(a[3], out, 0o600))
	case "decrypt":
		blob := must(os.ReadFile(a[2]))
		var out []byte
		var err error
		switch a[1] {
		case "gcm":
			out, err = gcmDec(loadAES(), blob)
		case "cbc":
			out, err = cbcDec(loadAES(), blob)
		case "rsa":
			out, err = rsaDec(loadPriv("rsa").(*rsa.PrivateKey), blob)
		case "ecdh":
			out, err = ecDec(ecPriv(), blob)
		default:
			check(errors.New(usage))
		}
		check(err)
		check(os.WriteFile(a[3], out, 0o600))
	case "hash":
		data := must(os.ReadFile(a[1]))
		fmt.Printf("SHA-256  %x\nSHA3-256 %x\n", sha256.Sum256(data), sha3.Sum256(data))
	case "sign":
		check(os.WriteFile(a[2], sign(loadPriv("sig").(*rsa.PrivateKey), must(os.ReadFile(a[1]))), 0o644))
	case "verify":
		check(verify(loadPub("sig").(*rsa.PublicKey), must(os.ReadFile(a[1])), must(os.ReadFile(a[2]))))
		fmt.Println("podpis POPRAWNY")
	case "bench":
		bench()
	}
}
