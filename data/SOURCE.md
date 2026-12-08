# Data Source

## Dataset

| Field | Value |
|---|---|
| Name | Air Quality |
| Repository | UCI Machine Learning Repository (University of California, Irvine) |
| Creator listed on the page | Saverio Vito |
| Donated to UCI | 2016-03-22 |
| DOI | [10.24432/C59K5F](https://doi.org/10.24432/C59K5F) |
| Dataset page | https://archive.ics.uci.edu/dataset/360/air+quality |
| Download URL used | https://archive.ics.uci.edu/static/public/360/air+quality.zip |
| Obtained on | 2026-12-08 (UTC), with `python -m src.download_data` |

Citation, as shown on the dataset page:

> Vito, S. (2008). Air Quality [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C59K5F.

Introductory paper listed on the page: S. D. Vito, E. Massera, M. Piga, L. Martinotto, G. Francia, "On field calibration of an electronic nose for benzene estimation in an urban pollution monitoring scenario", *Sensors and Actuators B: Chemical*, 2008.

## License

The dataset page states the license as **Creative Commons Attribution 4.0 International (CC BY 4.0)**: https://creativecommons.org/licenses/by/4.0/legalcode

The "Additional Information" text on the same page also says the dataset "can be used exclusively for research purposes" and that commercial purposes are excluded. These two statements are not fully consistent. Themis uses the data for non-commercial research and educational purposes only, which fits both, and attributes the source as CC BY 4.0 requires.

## Files

The archive and the files extracted from it are stored unmodified in `data/raw/`. They are not committed to Git; running the download script recreates them.

| File | Size (bytes) | SHA-256 |
|---|---:|---|
| `air_quality.zip` | 1,543,989 | `d4a64013fb385288a8a48d9d193ca7079b2e1bbddf6f8d458feb8c08ab2b8a2a` |
| `AirQualityUCI.csv` | 785,065 | `13277ae5d8581e80b7be09d47c7d3d06fe9b8e957078f2cf6e859f955e62f996` |
| `AirQualityUCI.xlsx` | 1,298,197 | `c92d102bb35cd4c0b42c0b6a1336c4065ccdca7069f80a6890ee1b7e3124bd5d` |

The download script prints these hashes on every run. If a hash differs from this table, the local copy is not the one used in this project.

## Notes on the Origin of the Data

- According to the dataset page, the data are hourly averages recorded by a multisensor device with five metal oxide sensors, deployed at road level in a polluted area of an Italian city. The city is not named on the page.
- Columns ending in `(GT)` ("ground truth") come from a co-located certified reference analyzer. Columns starting with `PT08` are raw responses of the low-cost sensors and have no physical units.
- The page states that missing values are tagged with `-200`.
- The page describes the recording period as March 2004 to February 2005. The CSV file itself runs from 2004-03-10 18:00 to 2005-04-04 14:00.
- The page reports 9,358 instances. The CSV file contains 9,357 data rows (plus a header and 114 empty trailing rows).
- The page mentions cross-sensitivities and concept and sensor drift in the sensor responses.
