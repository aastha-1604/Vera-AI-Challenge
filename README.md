
# VERA — Magicpin AI Challenge Ready Project

A stateful FastAPI implementation of the Magicpin VERA challenge contract, plus an interactive browser control room for local testing.

Try deployed application : https://magicpin-ai-challenge-oc5n.onrender.com/

## What is already implemented

- `POST /v1/context`: versioned, idempotent context storage
- `POST /v1/tick`: trigger selection, suppression, category/merchant/customer lookup, proactive message composition
- `POST /v1/reply`: multi-turn handling, YES/STOP intent preservation, auto-reply detection, graceful exit
- `GET /v1/healthz`: liveness + exact context counts
- `GET /v1/metadata`: submission identity
- First outbound template metadata
- Trigger-specific decision logic
- Customer-facing vs merchant-facing attribution
- Context-grounded copy with no intentional fabricated metrics
- Interactive dashboard at `/`
- Official challenge files retained in `challenge_reference/`

## Run in VS Code / Windows

Open this folder in VS Code, then:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open:
- Dashboard: `http://127.0.0.1:8000/`
- Swagger: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/v1/healthz`

## Before submission

1. Edit `/v1/metadata` in `app/main.py` with your real team name, members and email.
2. Run the official dataset generator inside `challenge_reference/dataset/`.
3. Use the official judge simulator against your local/public base URL.
4. Review messages for all canonical cases.
5. Deploy to a public HTTPS host and submit the base URL.
6. Do not commit secrets.

## Architecture

Judge → FastAPI → versioned context store → trigger decision engine → grounded composer → suppression/state → structured action.

The browser dashboard is only for you. The Magicpin judge interacts directly with the five `/v1/...` endpoints.
