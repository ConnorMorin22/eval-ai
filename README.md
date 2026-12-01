# FastAPI practice

A FastAPI backend that answers questions with OpenAI and stores users in PostgreSQL. It runs as two containers with Docker Compose.

## Stack

- **API:** FastAPI, SQLAlchemy, Pydantic
- **Database:** PostgreSQL 19
- **AI:** OpenAI Responses API
- **Runtime:** Docker Compose

## Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- An OpenAI API key with available credits

## Setup

1. Copy the two example env files:

   ```bash
   cp backend/.env.example backend/.env
   cp db/.env.example db/.env
   ```

2. Fill in the values:

   - `db/.env` sets the Postgres user, password, and database name. The database is created with these values the first time the container starts.
   - `backend/.env` holds your `OPENAI_API_KEY` and a `DATABASE_URL`. The user, password, and database name in the URL must match `db/.env`. Leave the host as `db`, the Compose service name.

   Both `.env` files are git-ignored. Never commit real keys.

## Run

```bash
docker compose up --build
```

The API waits until Postgres passes its healthcheck, then starts and creates the tables. Open the interactive docs at **http://localhost:8000/docs**.

To run in the background, add `-d`. To follow the logs, run `docker compose logs -f api`. To stop everything, run `docker compose down`.

## Endpoints

| Method | Path    | Body                              | Description                            |
|--------|---------|-----------------------------------|----------------------------------------|
| GET    | `/`     | none                              | Health check                           |
| POST   | `/api`  | `{"query": "..."}`                | Sends the query to OpenAI and returns the answer |
| POST   | `/user` | `{"name": "...", "email": "..."}` | Creates a user                         |

`POST /user` returns **422** for an invalid email and **409** if the email already exists.

## Common tasks

| You changed...                        | Run                                                 |
|---------------------------------------|-----------------------------------------------------|
| Python code or `requirements.txt`     | `docker compose up --build -d`                      |
| `.env` values or `docker-compose.yml` | `docker compose up -d`                              |
| A database model (tables or columns)  | `docker compose down -v`, then `docker compose up --build -d` |

### Resetting the database

Postgres data lives in the `pgdata` Docker volume, so it survives `docker compose down`. Tables are created on startup with `create_all`, which doesn't change tables that already exist. After changing a model, reset the database with:

```bash
docker compose down -v
```

**This deletes all data.** Migrations (Alembic) will replace this step later.

## Project structure

```
.
├── docker-compose.yml     # api + db services, pgdata volume
├── db/
│   └── .env.example       # Postgres credentials template
└── backend/
    ├── Dockerfile
    ├── requirements.txt
    ├── .env.example       # OpenAI key + DATABASE_URL template
    └── app/
        ├── main.py        # app setup, lifespan (creates tables), router registration
        ├── routers.py     # route definitions
        ├── services.py    # AI service and user database logic
        ├── database.py    # engine, session, get_db / DBsession dependency
        ├── models.py      # SQLAlchemy models (database tables)
        └── schema.py      # Pydantic schemas (request and response shapes)
```
