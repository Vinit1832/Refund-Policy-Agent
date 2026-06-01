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

## Edge Cases Fixed & Known Limitations

The system has been hardened against the following edge cases to prevent request failures and data inconsistencies:

### CRITICAL FIXES (affect core logic)

1. **Customer Refund History Not Tracked**
   - **Problem**: Customers' refund counts (`total_refunds`, `refunds_last_90_days`) were never incremented when refunds were approved.
   - **Impact**: Abuse detection failed - customers could exceed abuse limits undetected.
   - **Root Cause**: `log_decision()` in tools.py never called `db.update_customer()`.
   - **Solution**: When a refund is approved, now atomically updates customer history with increment operations and timestamps.
   - **Files Modified**: `backend/app/tools.py`, `backend/app/database.py`

2. **Order Status Not Persisted**
   - **Problem**: Order refund status changed in memory during workflow but was never saved to database.
   - **Impact**: Admin dashboard showed stale order statuses; decisions appeared to disappear.
   - **Root Cause**: Status field was updated in dict but `_save()` was never called.
   - **Solution**: Added `db.update_order()` method and call it after status changes to ensure atomicity.
   - **Files Modified**: `backend/app/tools.py`, `backend/app/database.py`

3. **Duplicate Refunds Not Prevented**
   - **Problem**: Customer could submit multiple refund requests for the same order/SKUs.
   - **Impact**: Multiple refunds of identical items, financial loss, confusion.
   - **Root Cause**: No duplicate validation in `process_refund_request()`.
   - **Solution**: Added `check_duplicate_refund()` which validates: (1) no overlapping SKUs within 24 hours, (2) timestamp tracking per order.
   - **Files Modified**: `backend/app/services/refund_service.py`

4. **Admin Override Not Updating Customer History**
   - **Problem**: Admin approvals of previously denied requests didn't increment refund counters.
   - **Impact**: Abuse detection inconsistent between agent and admin paths; customer accounting wrong.
   - **Root Cause**: Admin override only changed decision status, not customer statistics.
   - **Solution**: When admin transitions decision to "approved", now increments `total_refunds` and `refunds_last_90_days`.
   - **Files Modified**: `backend/app/routers/admin_routes.py`

5. **Refund Amount Not Validated**
   - **Problem**: System accepted refund amounts > order total or negative amounts.
   - **Impact**: Refunds of more money than spent; financial irregularities.
   - **Root Cause**: No validation checks on amount field.
   - **Solution**: Added `get_refund_amount()` which validates: amount > 0 AND amount ≤ order_total.
   - **Files Modified**: `backend/app/services/refund_service.py`

### IMPORTANT FIXES (affect workflows)

6. **ask_reason Intermediate State Not Handled Correctly**
   - **Problem**: Response format for "ask_reason" state (when LLM asks customer to clarify) included `request_id` and `amount`, causing frontend confusion.
   - **Impact**: Customer interface showed incomplete/confusing response with duplicate fields.
   - **Root Cause**: Response formatting didn't distinguish intermediate states from final decisions.
   - **Solution**: Created separate response path for `ask_reason` with `request_id=None` and clear instruction text.
   - **Files Modified**: `backend/app/routers/refund_routes.py`

7. **Escalation Flag Not Set Correctly**
   - **Problem**: `escalation_required` was only set based on `final_decision=="escalated"`, but policy also marks escalations.
   - **Impact**: Some escalations not flagged; admin missed cases requiring human review.
   - **Root Cause**: `_format_result()` didn't check `policy_result.decision` field.
   - **Solution**: Now explicitly checks both `final_decision` AND `policy_result.decision` for escalation marking.
   - **Files Modified**: `backend/app/agent_langgraph.py`

8. **Multiple Admin Overrides Allowed**
   - **Problem**: Admin could override the same decision multiple times.
   - **Impact**: Request history confusion; audit trail incomplete.
   - **Root Cause**: No override count tracking.
   - **Solution**: Added `override_count` field and `override_timestamp` tracking; rejects if count ≥ 1.
   - **Files Modified**: `backend/app/routers/admin_routes.py`

### SUPPORTING FIXES (prevent crashes)

9. **Missing Required Response Fields**
   - **Problem**: Fields like `reason`, `escalation_required`, `next_steps`, `ask_question` could be `None`, causing downstream errors.
   - **Impact**: Frontend crashes; inconsistent API responses.
   - **Root Cause**: Service layer didn't initialize all response fields.
   - **Solution**: Added sensible defaults: `reason="Request processed"`, `escalation_required=False`, `next_steps="Check your email"`.
   - **Files Modified**: `backend/app/services/refund_service.py`

10. **LLM Client Returns None Responses**
    - **Problem**: Groq API occasionally returns `None` for response.choices[0].message.content.
    - **Impact**: JSON parsing fails; reason validation crashes.
    - **Root Cause**: No null checks on LLM response fields.
    - **Solution**: Added explicit None checks before using content; logs warning and returns safe default.
    - **Files Modified**: `backend/app/llm_client.py`

11. **Datetime Parsing Failures**
    - **Problem**: Invalid ISO format strings crash `query_order()` when parsing order_date.
    - **Impact**: Order queries fail; refund requests can't proceed.
    - **Root Cause**: `datetime.fromisoformat()` throws ValueError on malformed dates.
    - **Solution**: Wrapped in try-except with fallback to current datetime; logs warning; uses 0 for `days_old`.
    - **Files Modified**: `backend/app/tools.py`

12. **Items List Uninitialized**
    - **Problem**: `items_to_refund` could be None or empty, causing index errors in validation.
    - **Impact**: SKU validation crashes with "NoneType is not subscriptable".
    - **Root Cause**: Agent didn't initialize items list; type checking missing.
    - **Solution**: Added explicit type checking and initialization: `items = []` if not valid list.
    - **Files Modified**: `backend/app/agent_langgraph.py`

13. **90-Day Refund Counter Never Reset**
    - **Problem**: Customer abuse flag stays set permanently even after 90-day window passes.
    - **Impact**: Customers permanently locked out from abuse detection; system bias against repeat customers.
    - **Root Cause**: `refunds_last_90_days` never decremented or reset.
    - **Solution**: Added `refunds_last_90_days_timestamp` tracking and `_reset_90_day_refund_counter()` function that resets counter after 90 days.
    - **Files Modified**: `backend/app/tools.py`

14. **Missing Order Fields Crash System**
    - **Problem**: Orders missing required fields (amount, items, status, etc.) cause KeyError crashes.
    - **Impact**: Entire refund process fails for corrupted orders; customer gets 500 error.
    - **Root Cause**: No field validation when orders loaded from database.
    - **Solution**: Added field validation in `query_order()` with sensible defaults; ensures all fields exist before use.
    - **Files Modified**: `backend/app/tools.py`

15. **Invalid SKUs Accepted**
    - **Problem**: Customers could refund SKUs not present in their orders.
    - **Impact**: Confusion, potential fraud; policy bypass.
    - **Root Cause**: No validation that SKUs exist in order items.
    - **Solution**: Added SKU existence check against order's item list; rejects with clear error if SKU not found.
    - **Files Modified**: `backend/app/tools.py`

16. **Negative Order Amounts Accepted**
    - **Problem**: Order could have negative `amount` field, bypassing policy checks.
    - **Impact**: Refund logic becomes nonsensical; escalation thresholds meaningless.
    - **Root Cause**: No validation on numeric fields during order load.
    - **Solution**: Added `amount < 0` check with warning log; sets to 0.0 if negative or non-numeric.
    - **Files Modified**: `backend/app/tools.py`

17. **Escalation History Not Tracked**
    - **Problem**: Customer escalations weren't being recorded with timestamps and state transitions.
    - **Impact**: No audit trail for escalations; admin can't see escalation history.
    - **Root Cause**: Escalation endpoint didn't persist history.
    - **Solution**: Added `escalation_history` list with state transitions, timestamps, and reasons tracked atomically.
    - **Files Modified**: `backend/app/routers/refund_routes.py`

### Testing Edge Cases

Run the comprehensive test suite to verify all edge case fixes:

```bash
cd backend
python -m pytest tests/test_edge_cases.py -v
```

This runs 11+ test cases covering:
- Customer history increment on approval
- Duplicate prevention (24-hour window)
- Amount validation (positive, ≤ order total)
- Order status persistence
- Admin override with customer history update
- Multiple override prevention
- Null field handling
- Zero/negative amount rejection
- Escalation audit trail
- 90-day counter reset
- SKU existence validation
