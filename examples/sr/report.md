# Analiza sesije 2026-11-24_19-41-03

Trajanje 3:29 (209 s), format sesije v2, bez videa, uređaj 23090RA98G.

## Sažetak

- Akcelerometar radi na 420.8 Hz, odstupanje razmaka uzoraka 0.000 ms, 0 rupa u uzorcima.
- GPS: 1.00 Hz, medijana tačnosti položaja 7.6 m, pređeno 5.23 km, najveća brzina 104 km/h.
- Ubrzanje: korelacija GPS i akcelerometra 0.78 (prihvatljivo), 25 intervala sa jasnim ubrzanjem. Ugao prema osi koju je telefon izračunao uživo: 5.2°.
- Smer kretanja: korelacija žiroskopa i GPS-a 0.986, nagib 0.95 (dobro).
- Bočno ubrzanje: korelacija 0.89, nagib 0.24 (treba da bude blizu 1).
- Skretanja: 1 nađeno u ovoj analizi.

**Pažnja:**

- GPS: 1 pauza duže od 2 s

## Zdravlje podataka

| senzor | uzoraka | Hz | odstupanje_ms | najduži_razmak_ms | rupe |
|---|---|---|---|---|---|
| accel | 87809 | 420.766 | 0.000 | 2.377 | 0 |
| gyro | 87809 | 420.766 | 0.000 | 2.377 | 0 |

GPS: 207 očitavanja, 1.00 Hz; tačnost položaja medijana 7.6 m (najgora 7.6 m); tačnost brzine oko ±3.6 km/h; kašnjenje prijema medijana 184 ms (najviše 260 ms).

Uređaj: baterija 56% → 55%, temperatura baterije 33.6 do 34.1 °C, najviši thermal_status 0.

## Osa vozila i ubrzanje

Osa napred u koordinatama telefona: (-0.35, 0.30, -0.89). Korelacija GPS ubrzanja i akcelerometra: **0.78**.

## Skretanja

| tajmer | direction | angle_deg | duration_s | kind | phone_direction | phone_angle_deg | phone_kind |
|---|---|---|---|---|---|---|---|
| 2:33 | right | -20.1 | 9.9 | curve | - | - | - |

Napomena: S-krivine (levo pa desno) se poništavaju jer se meri ukupan ugao, kao i u aplikaciji.

## Motor (frekvencije)

Nema dovoljno dugog mirovanja (nekoliko sekundi) za spektar u praznom hodu.


Najjača linija po stanju vožnje:

| stanje | najjača_linija_Hz_medijana | uzoraka |
|---|---|---|
| preko 50 km/h | 13.8 | 205 |

## Vibracije

| stanje | trajanje_s | motor_medijana | motor_p95 | put_medijana | put_p95 | put_max |
|---|---|---|---|---|---|---|
| preko 70 km/h | 206.70 | 2.21 | 3.09 | 0.22 | 0.45 | 1.76 |

Poređenje sa onim što je telefon izračunao uživo (odnos blizu 1 = isto):

| opseg | korelacija_sa_telefonom | odnos_medijana |
|---|---|---|
| engine | 0.829 | 0.976 |
| road | 0.818 | 0.987 |

## Markeri

Nijedan marker nije pritisnut u ovoj sesiji.

### Najjači udari u putnom opsegu (kandidati za proveru u videu)

| tajmer | put_pik | porast | brzina_kmh | marker_pritisnut |
|---|---|---|---|---|
| 1:21 | 1.76 | 1.50 | 94.58 | False |
| 1:54 | 1.25 | 1.00 | 93.80 | False |
| 3:25 | 1.22 | 0.96 | 88.71 | False |
| 1:03 | 1.04 | 0.82 | 95.35 | False |
| 3:09 | 1.02 | 0.79 | 85.49 | False |
| 1:32 | 1.00 | 0.76 | 94.20 | False |
| 1:46 | 0.98 | 0.73 | 92.18 | False |
| 2:59 | 0.88 | 0.63 | 85.09 | False |
| 3:14 | 0.80 | 0.57 | 89.02 | False |
| 0:33 | 0.76 | 0.54 | 89.35 | False |
| 3:19 | 0.78 | 0.54 | 88.66 | False |
| 1:57 | 0.74 | 0.47 | 93.57 | False |
| 2:53 | 0.72 | 0.47 | 81.09 | False |
| 1:39 | 0.66 | 0.42 | 91.46 | False |

## Grafici

![pregled.png](pregled.png)

![vibracije.png](vibracije.png)

![spektrogram.png](spektrogram.png)

![provere.png](provere.png)

![zdravlje.png](zdravlje.png)
