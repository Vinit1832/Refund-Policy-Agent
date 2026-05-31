# ARIA

ARIA (Automated Refund Intelligence Agent) is a containerized refund decision support system with:
- `backend`: FastAPI API server
- `frontend`: Streamlit customer refund assistant
- `admin`: Streamlit admin dashboard

## Prerequisites

- Docker Desktop or Docker Engine with Compose support
- Git clone of this repository
- **For LLM functionality:** Groq API key (free tier available at https://console.groq.com/keys)

## LLM Setup (Required for Reason Validation)

The system uses **Groq** for intelligent refund reason validation. To enable the LLM:

### 1. Get a Groq API Key
- Visit [Groq Console](https://console.groq.com/keys)
- Sign up (free) and create an API key
- Copy the key for the next step

### 2. Create a `.env` file
Copy `.env.example` to `.env` and add your Groq key:
```bash
cp .env.example .env
```

Then edit `.env` and add:
```env
GROQ_API_KEY=your_groq_api_key_here
```

### 3. Restart the stack
```bash
docker compose down
docker compose up --build
```

**Without LLM setup:** The system will still work but will ask customers to clarify their refund reasons instead of validating them automatically.

## Start the full stack

From the repo root:

```bash
docker compose up --build
```

This builds and starts all services:
- backend: `http://localhost:8000`
- frontend: `http://localhost:8501`
- admin: `http://localhost:8502`

## Service URLs

- Customer UI: `http://localhost:8501`
- Admin dashboard: `http://localhost:8502`
- Backend health: `http://localhost:8000/health`
- Backend API docs: `http://localhost:8000/docs`

### Admin Dashboard Features

After logging in with the default password (`admin123`), you can access:

- **System Status**: Backend health check, LLM configuration, and system connectivity
- **Decision Log**: Filter and review refund decisions
- **Decision Trace**: Inspect the reasoning and tool calls for a request
- **Metrics**: View recent decision totals, distribution, and refund amount summaries
- **Refund Policy**: View the complete refund policy rules and configuration
- **Settings**: Environment variables and system configuration details

## Default environment variables

The stack uses these values unless overridden in your shell or a `.env` file:

- `GROQ_API_KEY=` (empty = LLM disabled; set to enable reason validation)
- `LLM_PROVIDER=groq`
- `ADMIN_PASSWORD=admin123`
- `DEBUG=false`

Example `.env` file:

```env
GROQ_API_KEY=your_groq_api_key_here
ADMIN_PASSWORD=admin123
LLM_PROVIDER=groq
DEBUG=false
```

## Default admin login

- Password: `admin123`

## Customer demo credentials

The frontend app exposes demo user credentials in the login section.

## Stop the stack

```bash
docker compose down
```

## Architecture Overview

### Backend (FastAPI)
- **LLM Integration**: Uses LangGraph to orchestrate refund decision workflow
- **Groq LLM**: Intelligent reason validation against product types
- **Policy Engine**: Rule-based decision logic (age, amount, customer status)
- **Database**: JSON-based storage with refund requests and decisions
- **REST API**: Clean endpoints for customer refund requests and admin operations

### Frontend (Streamlit)
- **Customer Chat Interface**: Natural language refund requests
- **Order Management**: View personal order history and refund status
- **Decision Feedback**: Clear explanations with Request IDs
- **Escalation Path**: Request human review for denied refunds

### Admin Dashboard (Streamlit)
- **System Status**: Backend health and LLM connectivity
- **Decision Log**: Admin decision history with filters
- **Decision Trace**: Full trace details for individual refund requests
- **Metrics**: Recent approval, denial, escalation, and refund amount analytics
- **Policy Viewer**: Full refund policy rules and configuration
- **Settings**: Environment and system configuration management

## Notes

- `backend` stores data in `./data` via a Docker volume.
- `frontend` and `admin` containers connect to the backend using the internal Compose hostname `http://backend:8000`.
- If ports are already in use, update `docker-compose.yml` and use the matching host URL.
- If a service does not respond, inspect logs:

```bash
docker compose logs -f
```

## Troubleshooting

- If `http://localhost:8502` does not load, confirm the `admin` container is running and mapped to port `8502`.
- Use `docker compose ps` to verify service status.
- For backend connectivity issues, verify `http://localhost:8000/health` is reachable.
- Admin dashboard login requires the password configured in the `.env` file (default: `admin123`)
