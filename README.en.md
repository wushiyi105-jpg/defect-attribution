# Defect Attribution

Manufacturing quality and process improvement. This repository is an independent task tool for
the "quality / manufacturing" domain, not a generic chat wrapper.

## Stage

Stage B: SPC signals, weighted defect facts, hypothesis ranking, a real runtime-model selection
step, and 20 gates are implemented. Code scores every plausible cause hypothesis per station on
four evidence bands (defect distribution 40, control chart 30, severity 20, context 10); the
runtime model then selects the hypotheses to review this round and writes the verification method
and boundaries.

## Core model task

> 依据SPC与缺陷事实提出工序原因假设和复核顺序

Formal artifact: 缺陷原因复核计划

The model performs selection, explanation, and verification writing. Defect weights, defect rate,
control-chart rules, severity score, context score, hypothesis score, and ordering are computed by
code first and cannot be rewritten by the model. Missing model configuration, timeouts, invalid
output, unknown items, or gate failures keep an explicit failure state; they never fabricate
success.

## Quick start

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
export DEFECT_ATTRIBUTION_MODEL_BASE_URL=http://127.0.0.1:8000/v1
export DEFECT_ATTRIBUTION_MODEL_API_KEY=synthetic-key
export DEFECT_ATTRIBUTION_MODEL_NAME=synthetic-model
defect_attribution run --input examples/defect-attribution-case.json
uvicorn defect_attribution.iface.web:app --reload
```

- CLI: `intake`, `run`, `show`, `export`, `revise`, `confirm`, `history`, `doctor`.
- Web: `/`, `/intake`, `POST /reports`, `GET /reports`, `/reports/{id}`, `/reports/{id}/page`,
  `/reports/{id}/sheet`, `/reports/{id}/edits`, `/reports/{id}/confirm`, `/sample`, `/healthz`.
- Results are stored in SQLite (`build/defect-attribution.sqlite3`, table `defect_sheets`);
  confirmed plans are locked.

## Sample

`examples/defect-attribution-case.json` is synthetic: 5 stations, 13 defect records, 5 control
charts, 150 defective pieces out of 9,900 inspected (1.52%), 10 candidate hypotheses
(5 priority, 5 follow-up), total score 430.68.

## Author

Lucian Vale · GitHub @wushiyi105-jpg · LoretaKlohs@outlook.com
