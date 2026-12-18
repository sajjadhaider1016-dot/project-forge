# status-service

Deployed at the URL your operator gives you. `GET /health` must return 200 with body `ok`.
The service reports 503 when it cannot reach its database (DB_URL).
