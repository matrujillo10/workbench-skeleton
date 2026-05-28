# Experiments

One subdirectory per experiment, named `<yyyy-mm-dd>-<short-slug>`. Each contains:

- `config.yaml` — hyperparameters, seeds, dataset slice.
- `run.log` — output (gitignore if very large).
- `results.{json,md}` — summary metrics + qualitative notes.
- `notes.md` — what you learned. Promote interesting findings to KG via `/kg-add`.

Reproducibility-by-default — every experiment needs:
- seeds recorded,
- package versions (`uv pip freeze > frozen.txt` or rely on `uv.lock`),
- the exact command line.
