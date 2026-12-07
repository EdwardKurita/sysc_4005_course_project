### SYSC 4005 COURSE PROJECT

#### Regional Airport Passenger: Processing Simulation Study

---

### Setup

This project was initialized using uv ([uv documentation](https://docs.astral.sh/uv/)) and will be used for package and project management.

#### Installing uv

##### Unix

``` sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

##### Windows

``` powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### Run

``` sh
uv run simulator
```

To run many replications of one config and get 95% confidence intervals:

``` sh
uv run experiment                          # config/baseline.toml, replications from the config
uv run experiment config/other.toml -n 30  # another config, 30 replications
```

This writes `data/<config>_replications.csv` (one row per replication) and `data/<config>_summary.csv` (mean, standard deviation and 95% CI for every measure).

To compare alternatives with a reference config (paired-t intervals, Bonferroni-adjusted for the number of alternatives), after running them:

``` sh
uv run compare baseline checkin_1B_4C checkin_1B_5C checkin_2B_3C checkin_2B_4C
```

This writes `data/comparison_vs_<reference>.csv`.

#### Reproducing the report

Every experiment is a file in `config/`, and all of them use 50 replications and the seed in `seeds/seeds.txt`.

``` sh
uv run experiment config/*.toml
uv run compare baseline checkin_1B_4C checkin_1B_5C checkin_2B_3C checkin_2B_4C
uv run compare checkin_2B_4C checkin_1B_5C
uv run compare checkin_2B_4C_screens3 checkin_1B_5C_screens3
uv run compare demand30_checkin_2B_4C demand30_checkin_1B_5C
uv run compare demand50_checkin_2B_4C demand50_checkin_1B_5C
```

| Configs | Purpose |
| --- | --- |
| `baseline` | the system as described in the assignment |
| `checkin_*` | check-in staffing alternatives (business/coach counters), security at baseline |
| `checkin_*_screens3` | supplementary runs with a third coach security screen |
| `demand30_*`, `demand50_*` | sensitivity: 30 and 50 commuters per hour (baseline is 40) |

### Documentation

[![Conceptual Model](https://img.shields.io/badge/Conceptual%20Model-8A2BE2)](docs/conceptual_model.md)

### Project Structure

```
sysc_4005_course_project/
├── src/
|   └── sysc_4005_course_project/ (uv project directory)
|       ├── scripts/
|       |   ├── stats_analysis/
|       |   |   ├── [ code used for analysis of model output ]
|       |   |   └── ...
|       |   ├── fig_gen/
|       |   |   ├── [ code for figure generation based on model output ]
|       |   |   └── ...
|       |   ├── [ other scripts ]
|       |   └── ...
|       ├── model/
|       |   ├── [ code for the simulation model ]
|       |   └── ...
|       └── __init__.py
├── config/
|   ├── [ configuration files, so initial model state, etc. ]
|   └── ...
├── seeds/
|   ├── [ random seeds used (.txt) / seed generation ]
|   └── ...
├── data/
|   ├── [ (processed) model output ]
|   └── ...
├── .gitignore
├── .python-version
├── pyproject.toml
├── README.md
└── final_report.pdf
```

### Authors

|     Name      |     ID    |
| :-----------: | :-------: |
| Teddy Kurita  | 101267498 |
| Declan Koster | 101301649 |
