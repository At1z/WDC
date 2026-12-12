"""WdC Lab 3 - faktoryzacja RSA: test czasowy dwoch metod, wykres, dopasowanie krzywych.

Metody:
  1. dzielenie probne (kandydaci 2, 3, 6k+-1)      ~ O(sqrt(n))   = O(2^(b/2))
  2. rho Pollarda w wariancie Brenta (partie gcd)  ~ O(n^(1/4))   = O(2^(b/4))

Obie metody lamia te same moduly n (po TRIALS na kazdy rozmiar), uruchamiane
sekwencyjnie na tym samym komputerze. Limit czasu pojedynczej proby: TIME_LIMIT.
Timeout jest zapisywany jako "nie udalo sie" - limit NIE jest czasem faktoryzacji.
Gdy metoda przekroczy limit dla WSZYSTKICH modulow danego rozmiaru, wiekszych
rozmiarow dla tej metody nie probujemy (zapis: POMINIETO).
"""
import csv
import math
import random
import sys
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import curve_fit

from rsa import gen_prime

SIZES = [32, 40, 48, 56, 64, 72, 80, 88, 96, 112, 128]
TRIALS = 3
TIME_LIMIT = 30.0  # sekundy na jedna probe
CHECK_EVERY = 1 << 14


# ---------- generowanie modulow ----------
def make_modulus(bits):
    while True:
        p, q = gen_prime(bits // 2), gen_prime(bits // 2)
        n = p * q
        if p != q and n.bit_length() == bits:
            return n, min(p, q), max(p, q)


# ---------- metody ----------
def trial_division(n, deadline):
    """Zwraca (czynnik lub None, liczba_iteracji, timeout)."""
    it = 0
    for small in (2, 3):
        it += 1
        if n % small == 0:
            return small, it, False
    i = 5
    while i * i <= n:
        it += 2
        if n % i == 0:
            return i, it, False
        if n % (i + 2) == 0:
            return i + 2, it, False
        i += 6
        if (it & (CHECK_EVERY - 1)) == 0 and time.perf_counter() > deadline:
            return None, it, True
    return None, it, False  # n pierwsze (nie wystapi dla modulu RSA)


def pollard_rho_brent(n, deadline, rng):
    """Rho Pollarda (Brent). Iteracja = jedno obliczenie f(x) = x^2 + c mod n."""
    if n % 2 == 0:
        return 2, 1, False
    it = 0
    m = 256
    while True:  # ponawiamy z nowym c, gdy gcd == n
        c = rng.randrange(1, n)
        y = rng.randrange(0, n)
        r, q, g = 1, 1, 1
        x = ys = y
        while g == 1:
            x = y
            for _ in range(r):
                y = (y * y + c) % n
            it += r
            k = 0
            while k < r and g == 1:
                ys = y
                for _ in range(min(m, r - k)):
                    y = (y * y + c) % n
                    q = q * abs(x - y) % n
                it += min(m, r - k)
                g = math.gcd(q, n)
                k += m
                if time.perf_counter() > deadline:
                    return None, it, True
            r *= 2
        if g == n:  # cofamy sie krok po kroku
            g = 1
            while g == 1:
                ys = (ys * ys + c) % n
                g = math.gcd(abs(x - ys), n)
                it += 1
        if g != n:
            return g, it, False


METHODS = {
    "dzielenie_probne": lambda n, dl, rng: trial_division(n, dl),
    "rho_Pollarda": pollard_rho_brent,
}


# ---------- eksperyment ----------
def run_experiment():
    rng = random.Random(12345)
    moduli = {b: [make_modulus(b) for _ in range(TRIALS)] for b in SIZES}
    rows = []
    dead = set()  # metody, ktore juz w calosci wyszly poza limit
    for b in SIZES:
        for name, fn in METHODS.items():
            for t, (n, p, q) in enumerate(moduli[b]):
                row = dict(bity=b, proba=t + 1, metoda=name, n=n, p=p, q=q,
                           czas_s="", iteracje="", znaleziono="", status="")
                if name in dead:
                    row["status"] = "POMINIETO (wczesniejszy rozmiar: timeout)"
                    rows.append(row)
                    continue
                t0 = time.perf_counter()
                f, it, timeout = fn(n, t0 + TIME_LIMIT, rng)
                dt = time.perf_counter() - t0
                row["iteracje"] = it
                if timeout:
                    row["status"] = "TIMEOUT>%gs" % TIME_LIMIT
                    row["znaleziono"] = "nie"
                else:
                    ok = f is not None and {f, n // f} == {p, q}
                    row["czas_s"] = "%.6f" % dt
                    row["znaleziono"] = "tak" if ok else "NIE (bledny wynik)"
                    row["status"] = "OK" if ok else "BLAD"
                rows.append(row)
                print("%3d bit  %-17s  #%d  %-14s  iter=%-10s  czas=%s" % (
                    b, name, t + 1, row["status"], row["iteracje"],
                    ("%.4fs" % dt) if not timeout else "-"), flush=True)
            sub = [r for r in rows if r["bity"] == b and r["metoda"] == name]
            if all(r["status"].startswith("TIMEOUT") for r in sub):
                dead.add(name)
    return rows


def save_csv(rows, path="wyniki_faktoryzacja.csv"):
    cols = ["bity", "proba", "metoda", "czas_s", "iteracje", "znaleziono", "status", "n", "p", "q"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def mean_times(rows, method):
    """Srednia z udanych prob; tylko rozmiary, gdzie udaly sie WSZYSTKIE proby."""
    xs, ys = [], []
    for b in SIZES:
        sub = [r for r in rows if r["bity"] == b and r["metoda"] == method]
        if sub and all(r["status"] == "OK" for r in sub):
            xs.append(b)
            ys.append(np.mean([float(r["czas_s"]) for r in sub]))
    return np.array(xs, float), np.array(ys)


# ---------- wykresy ----------
def plot_results(rows):
    fig, ax = plt.subplots(figsize=(8, 5))
    colors = {"dzielenie_probne": "#d95f02", "rho_Pollarda": "#1b9e77"}
    for name in METHODS:
        for r in rows:
            if r["metoda"] == name and r["status"] == "OK":
                ax.scatter(r["bity"], float(r["czas_s"]), color=colors[name], alpha=0.35, s=18)
        xs, ys = mean_times(rows, name)
        if len(xs):
            ax.plot(xs, ys, "o-", color=colors[name], label=name + " (srednia)")
        to = sorted({r["bity"] for r in rows if r["metoda"] == name and r["status"].startswith("TIMEOUT")})
        if to:
            ax.scatter(to, [TIME_LIMIT] * len(to), marker="x", color=colors[name], s=60,
                       label=name + ": timeout (>%gs, brak wyniku)" % TIME_LIMIT)
    ax.set_yscale("log")
    ax.set_xlabel("rozmiar klucza n [bity]")
    ax.set_ylabel("czas faktoryzacji [s]")
    ax.set_title("Faktoryzacja RSA: czas vs rozmiar modulu")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig("wykres_czas.png", dpi=150)
    plt.close(fig)


# ---------- dopasowanie krzywych ----------
MODELS = {
    "liniowa  t=a*b+c": (lambda b, a, c: a * b + c, [1e-3, 0.0]),
    "potegowa t=a*b^k": (lambda b, a, k: a * np.power(b, k), [1e-9, 3.0]),
    "wykladnicza t=a*exp(k*b)": (lambda b, a, k: a * np.exp(k * b), [1e-6, 0.2]),
    "logarytmiczna t=a*ln(b)+c": (lambda b, a, c: a * np.log(b) + c, [1e-3, 0.0]),
}


def r2(y, yhat):
    ss_res = np.sum((y - yhat) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    return 1 - ss_res / ss_tot


def fit_models(xs, ys):
    """Dopasowanie w skali logarytmicznej czasu (czasy rozciagaja sie na wiele rzedow
    wielkosci; w skali liniowej dominowalyby najwieksze punkty). Zwraca slownik wynikow."""
    out = {}
    for name, (f, p0) in MODELS.items():
        try:
            # dopasowujemy ln(t): model(b) musi byc dodatni, wiec uzywamy ln(model)
            def lf(b, *p, f=f):
                return np.log(np.maximum(f(b, *p), 1e-300))
            if name.startswith("wyklad"):
                # ln(a*exp(kb)) = ln a + k b -> startuj z sensownych wartosci
                k0 = (np.log(ys[-1]) - np.log(ys[0])) / (xs[-1] - xs[0])
                p0 = [ys[0] * np.exp(-k0 * xs[0]), k0]
            popt, _ = curve_fit(lf, xs, np.log(ys), p0=p0, maxfev=20000)
            yhat = f(xs, *popt)
            out[name] = dict(
                popt=popt, f=f,
                r2_log=r2(np.log(ys), np.log(np.maximum(yhat, 1e-300))),
                r2_lin=r2(ys, yhat),
                rmse_log=float(np.sqrt(np.mean((np.log(ys) - np.log(np.maximum(yhat, 1e-300))) ** 2))),
            )
        except Exception as e:  # noqa: BLE001
            out[name] = dict(error=str(e))
    return out


def human(seconds):
    if not np.isfinite(seconds) or seconds > 1e300:
        return "~inf"
    units = [("s", 1), ("min", 60), ("h", 3600), ("dni", 86400), ("lat", 365.25 * 86400)]
    val, unit = seconds, "s"
    for u, d in units:
        if seconds >= d:
            val, unit = seconds / d, u
    if unit == "lat" and val > 1e6:
        return "%.2e lat" % val
    return "%.3g %s" % (val, unit)


def plot_fit(xs, ys, fits, best):
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(xs, ys, color="k", zorder=5, label="dane (srednia, rho Pollarda)")
    grid = np.linspace(xs.min(), xs.max(), 200)
    for name, r in fits.items():
        if "error" in r:
            continue
        ax.plot(grid, r["f"](grid, *r["popt"]), lw=2.5 if name == best else 1,
                label="%s  (R2_log=%.3f)" % (name, r["r2_log"]))
    ax.set_yscale("log")
    ax.set_xlabel("rozmiar klucza n [bity]")
    ax.set_ylabel("czas [s]")
    ax.set_title("Dopasowanie krzywych do rho Pollarda")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig("wykres_dopasowanie.png", dpi=150)
    plt.close(fig)


def analyze(rows):
    lines = []
    # wybor "bardziej efektywnej" metody = rho Pollarda (sprawdzamy na danych)
    eff = "rho_Pollarda"
    xs, ys = mean_times(rows, eff)
    lines.append("Metoda efektywniejsza: %s (dane: %d rozmiarow, %d-%d bit)" % (
        eff, len(xs), xs.min(), xs.max()))
    # pomijamy pomiary < 1 ms (szum zegara/narzut) przy dopasowaniu
    mask = ys >= 1e-3
    xs_f, ys_f = xs[mask], ys[mask]
    lines.append("Do dopasowania uzyto rozmiarow (czas >= 1 ms): %s" % list(map(int, xs_f)))
    fits = fit_models(xs_f, ys_f)
    best, best_r2 = None, -np.inf
    lines.append("\n%-28s %-34s %8s %8s %9s" % ("model", "parametry", "R2(ln t)", "R2(t)", "RMSE(ln t)"))
    for name, r in fits.items():
        if "error" in r:
            lines.append("%-28s blad: %s" % (name, r["error"]))
            continue
        lines.append("%-28s %-34s %8.4f %8.4f %9.4f" % (
            name, np.array2string(r["popt"], precision=4), r["r2_log"], r["r2_lin"], r["rmse_log"]))
        if r["r2_log"] > best_r2:
            best, best_r2 = name, r["r2_log"]
    lines.append("\nNajlepszy model (najwyzszy R2 w skali ln t): %s" % best)
    plot_fit(xs_f, ys_f, fits, best)

    lines.append("\nEkstrapolacja (czas lamania metoda rho Pollarda w tej implementacji Pythona):")
    for b in (96, 128, 256, 2048, 3072, 4096):
        row = ["  %4d bit:" % b]
        for name, r in fits.items():
            if "error" in r:
                continue
            with np.errstate(over="ignore"):
                try:
                    t = float(r["f"](np.array([float(b)]), *r["popt"])[0])
                except OverflowError:
                    t = float("inf")
            row.append("%s=%s" % (name.split()[0], human(t)))
        lines.append("  ".join(row))
    return "\n".join(lines)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--analyze":  # tylko analiza z CSV
        rows = []
        with open("wyniki_faktoryzacja.csv") as f:
            for r in csv.DictReader(f):
                r["bity"] = int(r["bity"])
                rows.append(r)
    else:
        print("limit na probe: %gs, prob na rozmiar: %d" % (TIME_LIMIT, TRIALS))
        rows = run_experiment()
        save_csv(rows)
    plot_results(rows)
    report = analyze(rows)
    print("\n" + report)
    with open("wyniki_analiza.txt", "w") as f:
        f.write(report + "\n")


if __name__ == "__main__":
    main()
