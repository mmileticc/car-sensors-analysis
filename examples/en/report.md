# Session analysis 2026-11-24_19-41-03

Duration 3:29 (209 s), session format v2, without video, device 23090RA98G.

## Summary

- The accelerometer runs at 420.8 Hz, sample spacing deviation 0.000 ms, 0 gaps in the samples.
- GPS: 1.00 Hz, median position accuracy 7.6 m, distance 5.23 km, top speed 104 km/h.
- Acceleration: GPS vs accelerometer correlation 0.78 (acceptable), 25 intervals with clear acceleration. Angle to the axis the phone computed live: 5.2°.
- Heading: gyroscope vs GPS correlation 0.986, slope 0.95 (good).
- Lateral acceleration: correlation 0.89, slope 0.24 (should be close to 1).
- Turns: 1 found in this analysis.

**Warnings:**

- GPS: 1 pause(s) longer than 2 s

## Data health

| sensor | samples | Hz | deviation_ms | longest_gap_ms | gaps |
|---|---|---|---|---|---|
| accel | 87809 | 420.766 | 0.000 | 2.377 | 0 |
| gyro | 87809 | 420.766 | 0.000 | 2.377 | 0 |

GPS: 207 fixes, 1.00 Hz; position accuracy median 7.6 m (worst 7.6 m); speed accuracy about ±3.6 km/h; reception delay median 184 ms (max 260 ms).

Device: battery 56% → 55%, battery temperature 33.6 to 34.1 °C, highest thermal_status 0.

## Vehicle axis and acceleration

Forward axis in phone coordinates: (-0.35, 0.30, -0.89). Correlation of GPS acceleration and accelerometer: **0.78**.

## Turns

| timer | direction | angle_deg | duration_s | kind | phone_direction | phone_angle_deg | phone_kind |
|---|---|---|---|---|---|---|---|
| 2:33 | right | -20.1 | 9.9 | curve | - | - | - |

Note: S-curves (left then right) cancel out because the total angle is measured, as in the app.

## Engine (frequencies)

Not enough standstill (a few seconds) for an idle spectrum.


Strongest line by driving state:

| state | strongest_line_Hz_median | samples |
|---|---|---|
| over 50 km/h | 13.8 | 205 |

## Vibration

| state | duration_s | engine_median | engine_p95 | road_median | road_p95 | road_max |
|---|---|---|---|---|---|---|
| over 70 km/h | 206.70 | 2.21 | 3.09 | 0.22 | 0.45 | 1.76 |

Comparison with what the phone computed live (a ratio near 1 = the same):

| band | correlation_with_phone | median_ratio |
|---|---|---|
| engine | 0.829 | 0.976 |
| road | 0.818 | 0.987 |

## Markers

No marker was pressed in this session.

### Strongest hits in the road band (candidates to check in the video)

| timer | road_peak | rise | speed_kmh | marker_pressed |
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

## Figures

![overview.png](overview.png)

![vibration.png](vibration.png)

![spectrogram.png](spectrogram.png)

![checks.png](checks.png)

![health.png](health.png)
