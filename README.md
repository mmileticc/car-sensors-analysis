# car-sensors-analysis

Offline analysis of the sessions recorded by the Android app
[car-sensors-android](https://github.com/mmileticc/car-sensors-android). The input is the folder of one
session (`session.json`, `accel.csv`, `gyro.csv`, `gps.csv`, `derived_10hz.csv`, `device.csv`, `events.csv`);
the output is a `report.md` with numbers and tables plus a few PNG plots. The same program also runs as a
small web service, so a recording can be analyzed right after a drive.

This is part of a larger proof of concept, *Acoustic Car Mechanic*: suggesting mechanical faults from what a
phone senses in a car. The analysis here is the preparation step (data checks, features, labels) on which
machine learning would be built later. It is not machine learning itself.

## Example

One highway drive (about 3.5 minutes, up to 104 km/h, phone fixed in the cabin), analyzed:
[English report](examples/en/report.md) · [Serbian report](examples/sr/report.md)

![Vibration spectrogram of the example drive](examples/en/spectrogram.png)

The bright horizontal lines in the spectrogram are engine harmonics; they rise and fall with speed.
The report also contains health checks of the recording, turn detection, vibration statistics by speed
and the sensor cross-checks.

## Running it locally

```
python -m venv .venv
.venv\Scripts\activate                # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python analyze_session.py <session folder>
python analyze_session.py <session> --out some\folder     # different output folder
python analyze_session.py <session> --no-plots            # report.md only
python analyze_session.py <session> --lang en             # English report (default: Serbian)
```

The result is in `output/<session name>/report.md` (a Markdown preview shows the plots too).

In PyCharm: open the folder, add a virtualenv interpreter, install `requirements.txt`, and put the session
path into the **Parameters** field of the run configuration for `analyze_session.py`.

Tests: `pytest`. They build a synthetic drive with a known truth (known phone tilt, known engine tone, one
turn, one bump) and check that the analysis recovers it.

## What the analysis does (in order)

| Step | Module | What it computes |
|---|---|---|
| Loading | `session.py` | CSV files into pandas tables; each has `t_s` = seconds from the start of the session (zero of the timer on the phone and in the video) |
| Health | `health.py` | real sample rate and gaps, GPS accuracy and delay, temperature and `thermal_status` |
| Vehicle axes | `vehicle_frame.py` | "up" from a slow average of the accelerometer; "forward" from comparison with GPS acceleration; left = up x forward |
| Turns | `turns.py` | turn detection from the gyroscope, comparison with the phone, direction check against GPS and lateral acceleration against speed x yaw rate |
| Engine | `engine_spectrum.py` | spectrogram, strongest line over time, idle lines (with both rpm estimates) |
| Vibration | `road_vibration.py` | engine band (> 10 Hz) and road band (1 to 10 Hz, vertical), statistics by speed, bump candidates |
| Markers | `markers.py` | the driver's button presses (pothole, speed bump, other) and the region of raised vibration before them |
| Plots | `plots.py` | `overview`, `vibration`, `spectrogram`, `checks`, `health` |
| Report | `report.py` | `report.md` |

`pipeline.py` ties the steps together, `cli.py` is the command line, and `config.py` holds the thresholds,
which must match the ones in the app so that the comparison with what the phone computed live is fair.

## Structure

```
car-sensors-analysis/
├── analyze_session.py        # entry point: python analyze_session.py <session folder>
├── carsensors/               # library (each file does one thing)
├── server/                   # small web service (FastAPI): session zip -> HTML report
├── tests/                    # pytest, synthetic drive in conftest.py
├── examples/                 # one analyzed drive, in English (en/) and Serbian (sr/)
├── output/                   # results of your own runs (git-ignored)
├── Dockerfile                # for hosting (SnapDeploy and similar)
├── requirements.txt          # analysis (+ pytest, httpx for tests)
├── requirements-server.txt   # analysis + web service
└── pytest.ini
```

## Web service (quick analysis after a drive)

The same program behind one HTTP call: send the zip of a session folder, get back an HTML report with plots.

```
pip install -r requirements-server.txt
set API_TOKEN=something-long          # Windows; on Linux: export API_TOKEN=...
uvicorn server.app:app --port 8000    # exactly ONE process (no --workers 2)
```

- `GET /` is a page for uploading a zip (the token goes into a field), `GET /health` is for pings,
  `POST /analyze` is for programs:
  `curl -H "X-Token: ..." -F file=@session.zip http://localhost:8000/analyze -o report.html`
- **`API_TOKEN` is required.** Without it `/analyze` answers 503 (`ALLOW_NO_TOKEN=1` is for local testing only).
- Each analysis runs in its own process (memory is returned to the system, there is a time limit), and only
  one runs at a time; a second request gets 503.
- Limits (environment variables): `MAX_UPLOAD_MB` (100), `MAX_UNPACKED_MB` (45, about 20 minutes of driving),
  `ANALYSIS_TIMEOUT_S` (100). Measured: peak memory is about 165 MB + 4.5 x the unpacked session size, so
  45 MB fits in 512 MB. Analyze longer drives locally.
- The zip may contain the session folder or only its contents (it must contain `session.json`).
- Nothing is kept: everything is deleted as soon as the report is returned. The report contains data derived
  from GPS, so responses carry `Cache-Control: no-store`.
- Docker: `docker build -t carsensors .` then `docker run -p 8000:8000 -e API_TOKEN=... carsensors`.

## Reading the result

- The **summary** at the top of the report says whether the recording is sound and whether the sensors agree
  (acceleration correlation about 0.8 or more, direction about 0.95 or more, lateral-acceleration slope near 1).
- **Engine:** without an OBD2 adapter it is not known whether the strongest line is the 1st or 2nd order, so
  both rpm estimates are given. For a 4-stroke 4-cylinder engine the 2nd order is usually stronger
  (`rpm = 30 x f`).
- **Bump candidates** are moments in the video worth looking at; the `marker_pressed` column says whether the
  driver pressed the button then.
- Old sessions (format v1) have no separate engine and road bands and no markers, so those comparisons are
  missing. The angle to the axis the phone computed live back then is not reliable (it used the unusable
  TYPE_GRAVITY).

## Limitations

- Turn detection and the marker span follow the rules from the app, so they share its weaknesses (for example,
  S-curves cancel out).
- A long drive needs memory: 3 hours is about 4.5 million samples per sensor (count on several GB of RAM and a
  few minutes).
- This is not machine learning; it is the preparation (data checks, features, labels) on which ML is built.
