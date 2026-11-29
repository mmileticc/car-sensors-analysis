# CarSensorsAnalysisProgram

Analiza sesija koje snima Android aplikacija **CarSensorsTestApp** (folder pored ovog projekta).
Ulaz je folder jedne sesije (`session.json`, `accel.csv`, `gyro.csv`, `gps.csv`, `derived_10hz.csv`,
`device.csv`, `events.csv`), a izlaz je `report.md` sa brojevima i tabelama i nekoliko PNG grafika.

## Pokretanje u PyCharm-u

1. `File → Open…` i izaberi folder `CarSensorsAnalysisProgram`.
2. Interpreter: `Settings → Project → Python Interpreter → Add Interpreter → Virtualenv (New)`.
3. PyCharm sam nudi da instalira pakete iz `requirements.txt` (ili: `pip install -r requirements.txt`).
4. Desni klik na `analyze_session.py → Modify Run Configuration…` i u polje **Parameters** upiši putanju
   do sesije, na primer `"C:\Users\Miletic\Desktop\Acoustic Car\CarSensorsDataRecorded\2026-11-03_08-43-35"`.
5. Run. Rezultat je u `output/<ime sesije>/report.md` (otvori ga u PyCharm-u, pregled Markdown-a prikazuje i grafike).

Iz terminala je isto:

```
python analyze_session.py "C:\Users\Miletic\Desktop\Acoustic Car\CarSensorsDataRecorded\2026-11-03_08-43-35"
python analyze_session.py <sesija> --out neki\folder     # drugi izlazni folder
python analyze_session.py <sesija> --no-plots            # samo report.md
```

Testovi: `pytest` (ili desni klik na folder `tests → Run pytest`). Testovi prave sintetičku vožnju sa poznatom
istinom (poznat nagib telefona, poznat ton motora, jedno skretanje, jedan udar) i proveravaju da analiza to vrati.

## Šta analiza radi (redom)

| Korak | Modul | Šta računa |
|---|---|---|
| Učitavanje | `session.py` | CSV fajlovi u pandas tabele; svaka ima `t_s` = sekunde od početka sesije (nula tajmera na telefonu i u videu) |
| Zdravlje | `health.py` | stvarna frekvencija i rupe u uzorcima, GPS tačnost i kašnjenje, temperatura i `thermal_status` |
| Ose vozila | `vehicle_frame.py` | "gore" iz sporog proseka akcelerometra; "napred" iz poređenja sa GPS ubrzanjem; levo = gore × napred |
| Skretanja | `turns.py` | detekcija skretanja iz žiroskopa, poređenje sa telefonom, provera smera naspram GPS-a i bočnog ubrzanja naspram brzina × žiroskop |
| Motor | `engine_spectrum.py` | spektrogram, najjača linija kroz vreme, linije u praznom hodu (sa obe procene obrtaja) |
| Vibracije | `road_vibration.py` | opseg motora (> 10 Hz) i puta (1 do 10 Hz, vertikalno), statistika po brzini, kandidati za udare |
| Markeri | `markers.py` | tvoji pritisci (rupa, ležeći, ostalo) i oblast povišenih vibracija iza njih |
| Grafici | `plots.py` | `pregled`, `vibracije`, `spektrogram`, `provere`, `zdravlje` |
| Izveštaj | `report.py` | `report.md` |

`pipeline.py` spaja sve korake, `cli.py` je komandna linija, a `config.py` sadrži pragove koji moraju da budu
isti kao u aplikaciji (da bi poređenje sa onim što je telefon izračunao uživo bilo pošteno).

## Struktura

```
CarSensorsAnalysisProgram/
├── analyze_session.py        # ulaz: python analyze_session.py <folder sesije>
├── carsensors/               # biblioteka (svaki fajl radi jednu stvar)
├── server/                   # mali web servis (FastAPI): zip sesije -> HTML izveštaj
├── tests/                    # pytest, sintetička vožnja u conftest.py
├── output/                   # rezultati (u .gitignore); tu je i jedan primer
├── Dockerfile                # za hosting (SnapDeploy i slično)
├── requirements.txt          # analiza (+ pytest, httpx za testove)
├── requirements-server.txt   # analiza + web servis
└── pytest.ini
```

## Web servis (brza analiza posle vožnje)

Isti program iza jednog HTTP poziva: pošalješ zip foldera sesije, dobiješ HTML izveštaj sa slikama.

```
pip install -r requirements-server.txt
set API_TOKEN=nesto-dugacko          # Windows; na Linuxu: export API_TOKEN=...
uvicorn server.app:app --port 8000   # samo JEDAN proces (nema --workers 2)
```

- `GET /` stranica za slanje zipa (token se upisuje u polje), `GET /health` za ping, `POST /analyze` za programe:
  `curl -H "X-Token: ..." -F file=@sesija.zip http://localhost:8000/analyze -o izvestaj.html`
- **`API_TOKEN` je obavezan.** Bez njega `/analyze` vraća 503 (`ALLOW_NO_TOKEN=1` samo za lokalno testiranje).
- Svaka analiza ide u poseban proces (memorija se vrati sistemu, ima vremensko ograničenje), a istovremeno radi
  samo jedna; druga dobija 503.
- Ograničenja (promenljive okruženja): `MAX_UPLOAD_MB` (100), `MAX_UNPACKED_MB` (45, oko 20 min vožnje),
  `ANALYSIS_TIMEOUT_S` (100). Izmereno: vrh memorije je oko 165 MB + 4,5 x veličina raspakovane sesije,
  pa 45 MB stane u 512 MB. Duže vožnje analiziraj lokalno.
- Zip može da sadrži folder sesije ili samo njen sadržaj (mora da ima `session.json`).
- Podaci se ne čuvaju: sve se briše čim se izveštaj vrati. Izveštaj ima GPS izvedene podatke, pa je `Cache-Control: no-store`.
- Docker: `docker build -t carsensors .` pa `docker run -p 8000:8000 -e API_TOKEN=... carsensors`.

## Kako čitati rezultat

- **Sažetak** na vrhu izveštaja kaže da li je snimak ispravan i da li se senzori slažu (korelacija ubrzanja
  oko 0,8 ili više, smera oko 0,95 ili više, nagib bočnog ubrzanja blizu 1).
- **Motor:** bez OBD2 adaptera se ne zna da li je najjača linija 1. ili 2. red, pa su date obe procene obrtaja.
  Za 4-taktni motor sa 4 cilindra obično je jači 2. red (`obrtaji = 30 × f`).
- **Kandidati za udare** su trenuci u videu koje vredi pogledati; kolona `marker_pritisnut` kaže da li si tad
  pritisnuo dugme.
- Stare sesije (format v1) nemaju zasebne opsege motora i puta ni markere, pa tih poređenja nema.
  Ugao prema osi koju je telefon tada izračunao uživo nije merodavan (koristio je neupotrebljiv TYPE_GRAVITY).

## Ograničenja

- Detekcija skretanja i raspon markera prate pravila iz aplikacije, pa dele njene slabosti (npr. S-krivine se poništavaju).
- Dugačka vožnja traži memoriju: 3 sata je oko 4,5 miliona uzoraka po senzoru (računaj nekoliko GB RAM-a i nekoliko minuta).
- Ovo nije mašinsko učenje; ovo je priprema (provera podataka, osobine, oznake) na kojoj se ML tek gradi.
