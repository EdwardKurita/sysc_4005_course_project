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
