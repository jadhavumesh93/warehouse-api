# Warehouse Management System - API

This is the Django REST Framework backend for the Warehouse Management System. 
The frontend (UI) repository is available here: [https://github.com/jadhavumesh93/warehouse-ui](https://github.com/jadhavumesh93/warehouse-ui).

## Supported Python Version
- **Python** 3.10+
- **Django:** 5.x
- **Database:** SQLite (local), PostgreSQL (hosted)

## Local Setup
1. Create and activate a virtual environment:
   ```
   # bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Mac/Linux:
   source .venv/bin/activate
   ```

2. Install Dependencies:
   ```
   pip install -r requirements.txt
   ```

3. Environment vairables:
    
   - Copy .env.example to .env.
   - Ensure SQLITE_PATH is set to the desired path for your local SQLite database (e.g., ./db.sqlite3).
   - Provide the six EVAL_* variables to create the demo accounts during seeding.

4. Migrate and Seed the Database:
   The project uses SQLite locally by default. To prepare a fresh database:
   ```
   python manage.py migrate --noinput
   python manage.py seed_demo
   ```
   (Note: The `seed_demo` command is idempotent and reads from `EVAL_*` environment variables to create the demo admin, auditor, and technician users. It also seeds the 25 warehouse locations, shuttle and historical chart data).

5. Run the Development Server:
   ```
   python manage.py runserver 127.0.0.1:8000 --noreload
   ```

## API Routes Summary
- `POST /api/auth/login/` - Obtain JWT access & refresh tokens.

- `POST /api/auth/refresh/` - Refresh an access token.

- `GET /api/locations/` - Retrieve the 5x5 warehouse map state.

- `POST /api/pallets/load/` - Create a pallet at a destination (Admin/Technician only).

- `POST /api/pallets/{id}/unload/` - Remove a pallet from stock (Admin/Technician only).

- `GET /api/shuttle/` - Retrieve shuttle status.

- `GET /api/dashboard/summary/` - Retrieve current occupancy counts.

- `GET /api/dashboard/history/` - Retrieve 7-day historical occupancy.

## Deployment Notes (Hosted)
- **Database**: The hosted API uses a managed PostgreSQL database. The `DATABASE_URL` environment variable is used to override the local SQLite configuration (`dj-database-url` is used for parsing).

- **Static Files**: Served via WhiteNoise `(whitenoise.middleware.WhiteNoiseMiddleware)`.

- **Build Process**: The `build.sh` script handles `pip install`, `collectstatic`, `migrate`, and `seed_demo` on deployment platforms like Render.

- **Cold Starts**: The API is hosted on Render's free tier and will cold-start after 15 minutes of inactivity, taking 30-50 seconds to respond to the first request.

## Execution Conventions
- The evaluator can run migrations and start the server using the standard commands documented above.

- Setup configuration (environment variables, setup commands, and readiness path) is defined in `evaluation.json`.

- Playwright end-to-end tests are located in the UI repository.