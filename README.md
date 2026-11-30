
# Hotel Booking System

A RESTful hotel room booking system developed as a technical assignment for the Backend Developer position at Ganjeh.

The system provides room management and automatic room allocation based on the requested number of beds, view, and booking dates, while preventing overlapping reservations through the booking service.

## Features

- Room management with CRUD operations
- Automatic room allocation
- Exact matching of room capacity and view
- Booking date validation
- Overlapping reservation detection
- Concurrent booking protection using database row-level locking
- Database-level constraints
- Read-only Django admin interface for rooms and bookings
- Automated model, service, API, and concurrency tests

## Tech Stack

| Technology | Version |
|------------|---------|
| Python | 3.13.7 |
| Django | 5.2.19 |
| Django REST Framework | 3.18.3 |
| PostgreSQL | 17.10 |
| Psycopg | 3.3.9 |
| Python-dotenv | 1.2.4 |

## Project Structure

```text
Hotel-booking-system/
├── bookings/
│   ├── migrations/
│   ├── admin.py
│   ├── models.py
│   ├── serializers.py
│   ├── services.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── rooms/
│   ├── migrations/
│   ├── admin.py
│   ├── models.py
│   ├── serializers.py
│   ├── services.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
└── README.md
```

## Installation and Setup

### Prerequisites

- Python 3.13
- PostgreSQL
- Git

The following instructions are intended for a Linux development environment.

### 1. Clone the repository

```bash
git clone https://github.com/fekridotwork/Hotel-booking-system.git
cd Hotel-booking-system
```

### 2. Create and activate a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure PostgreSQL

Open the PostgreSQL shell:

```bash
sudo -u postgres psql
```

Create a database and a dedicated database user:

```sql
CREATE USER hotel_booking_user
WITH PASSWORD 'your_database_password';

CREATE DATABASE hotel_booking_db
OWNER hotel_booking_user;
```

Exit PostgreSQL:

```sql
\q
```

### 5. Configure environment variables

Create a local environment file:

```bash
cp .env.example .env
```

Update the `.env` file with your configuration:

```env
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

DB_NAME=hotel_booking_db
DB_USER=hotel_booking_user
DB_PASSWORD=your_database_password
DB_HOST=localhost
DB_PORT=5432
```

Generate a Django secret key if needed:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

The `.env` file must not be committed to version control.

### 6. Apply database migrations

```bash
python manage.py migrate
```

### 7. Create a superuser

```bash
python manage.py createsuperuser
```

Django's built-in user model is used for booking ownership. An existing user ID is required when creating a booking.

Additional users can be created through the Django admin interface.

### 8. Start the development server

```bash
python manage.py runserver
```

The application is available at:

- API: http://127.0.0.1:8000/api/
- Admin: http://127.0.0.1:8000/admin/

## API Documentation

Base URL:

```text
http://127.0.0.1:8000/api/
```

### Room Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/rooms/` | List all rooms |
| POST | `/api/rooms/` | Create a room |
| GET | `/api/rooms/{id}/` | Retrieve a room |
| PUT | `/api/rooms/{id}/` | Fully update a room |
| PATCH | `/api/rooms/{id}/` | Partially update a room |
| DELETE | `/api/rooms/{id}/` | Delete a room |

### Create a Room

**POST** `/api/rooms/`

Request:

```json
{
    "label": "101",
    "beds": 2,
    "view": "sea"
}
```

Example response — `201 Created`:

```json
{
    "id": 1,
    "label": "101",
    "beds": 2,
    "view": "sea"
}
```

### Room Fields

| Field | Type | Description |
|-------|------|-------------|
| id | Integer | Automatically generated identifier |
| label | String | Unique room label, maximum 100 characters |
| beds | Integer | Number of beds, between 1 and 5 |
| view | String | One of `sea`, `mountain`, or `yard` |

### Update a Room

**PATCH** `/api/rooms/1/`

Request:

```json
{
    "label": "102"
}
```

Successful response: `200 OK`

### Delete a Room

**DELETE** `/api/rooms/1/`

Successful response: `204 No Content`

Rooms with existing bookings cannot be deleted.

### Booking Endpoint

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/bookings/` | Create a booking and automatically assign a room |

### Create a Booking

**POST** `/api/bookings/`

Request:

```json
{
    "user": 1,
    "beds": 2,
    "view": "sea",
    "check_in": "2030-01-10T14:00:00Z",
    "check_out": "2030-01-12T12:00:00Z"
}
```

Example response — `201 Created`:

```json
{
    "id": 1,
    "user": 1,
    "check_in": "2030-01-10T14:00:00Z",
    "check_out": "2030-01-12T12:00:00Z",
    "room": 1
}
```

The user ID must refer to an existing user, and the requested check-in must be in the future or at the current time.

The response contains the assigned room ID. Room selection is handled automatically by the booking service.

The `beds` and `view` fields are write-only request parameters, while `room` is a read-only response field.

If no matching room is available, the API returns `400 Bad Request`.

Example:

```json
{
    "detail": [
        "No matching room is available."
    ]
}
```

### HTTP Status Codes

| Status Code | Description |
|-------------|-------------|
| 200 | Successful retrieval or update |
| 201 | Successful creation |
| 204 | Successful deletion |
| 400 | Invalid input or business rule violation |
| 404 | Resource not found |
| 405 | HTTP method not allowed |

## Business Rules

### Room Management

- Room labels must be unique.
- Room capacity must be between 1 and 5 beds.
- Room views must be sea, mountain, or yard.
- Room capacity and view cannot be changed while current or future bookings exist.
- Room labels can be updated regardless of booking status.
- Rooms with any existing bookings, including historical bookings, cannot be deleted.

### Booking Management

- A booking must reference an existing user.
- Check-in cannot be in the past.
- Check-out must be after check-in.
- Requested capacity and view must match the room exactly.
- The system selects the first available matching room ordered by ID.
- Overlapping bookings for the same room are not allowed through the booking service.
- Adjacent bookings are allowed.
- Check-in and check-out times are flexible rather than restricted to fixed hotel hours.

## Architecture

The project follows a modular monolithic architecture with two Django applications:

- `rooms`: responsible for room management.
- `bookings`: responsible for reservations and room allocation.

Business logic is separated from the API layer through service functions.

```text
HTTP Request
     |
     v
    View
     |
     v
 Serializer
     |
     v
   Service
     |
     v
 Model / ORM
     |
     v
 PostgreSQL
```

Views handle HTTP requests and responses, serializers handle input validation and representation, services implement business rules, and models define database structures and constraints.

Simple CRUD operations may use Django REST Framework's built-in model serializer behavior directly.

### Data Model

```mermaid
erDiagram
    USER ||--o{ BOOKING : makes
    ROOM ||--o{ BOOKING : has

    ROOM {
        int id PK
        string label UK
        int beds
        string view
    }

    BOOKING {
        int id PK
        int user_id FK
        int room_id FK
        datetime check_in
        datetime check_out
    }
```

The booking model uses Django's built-in user model.

Both foreign keys use `PROTECT` to prevent accidental deletion of related users and rooms.

### Database Constraints

Database constraints enforce:

- Unique room labels
- Valid room capacity
- Valid room views
- Check-out after check-in
- Referential integrity

A composite index on room, check-in, and check-out supports booking overlap queries.

## Overlap Detection

Two bookings overlap when both of the following conditions are true:

```text
existing_check_in < requested_check_out
existing_check_out > requested_check_in
```

The booking service implements this logic using Django ORM:

```python
room.bookings.filter(
    check_in__lt=check_out,
    check_out__gt=check_in,
).exists()
```

Strict comparisons allow one booking to begin exactly when another booking ends.

## Concurrency Control

Concurrent booking requests may cause a race condition if multiple requests attempt to reserve the same available room.

To address this problem, the booking service uses:

- `transaction.atomic()`
- `select_for_update()`
- Consistent room ordering by ID

The service locks matching room rows within a database transaction before checking availability and creating a booking.

Concurrent requests targeting the same locked rooms must wait until the transaction completes. Availability is then checked before a new booking is created.

Room update and deletion services also use row-level locking to coordinate changes with booking operations.

This approach prevents overlapping reservations through the implemented service layer under PostgreSQL's default transaction isolation level.

## Testing

The project uses Django's built-in testing framework and Django REST Framework's API testing tools.

### Database Permissions

Django creates a separate test database when running tests.

For a local development environment, grant the database user permission to create databases:

```bash
sudo -u postgres psql
```

```sql
ALTER ROLE hotel_booking_user CREATEDB;
\q
```

### Run All Tests

```bash
python manage.py test
```

### Run Application Tests

```bash
python manage.py test rooms
python manage.py test bookings
```

### Run Concurrency Tests

```bash
python manage.py test bookings.tests.BookingConcurrencyTests -v 2
```

Concurrency tests require PostgreSQL and use `TransactionTestCase` with separate threads and database connections.

### Test Coverage Summary

| Test Category | Number of Tests |
|---------------|-----------------|
| Room Model | 11 |
| Room Service | 12 |
| Room API | 17 |
| Booking Model | 8 |
| Booking Service | 13 |
| Booking API | 15 |
| Booking Concurrency | 3 |
| **Total** | **79** |

Latest local test result:

```text
Ran 79 tests in 4.529s

OK
```

## Design Decisions

- **PostgreSQL:** Selected for relational integrity, database constraints, transactions, and row-level locking.
- **Separate Django applications:** Room management and booking responsibilities are separated to improve maintainability.
- **Service layer:** Business logic is separated from HTTP handling and serializer validation.
- **Pessimistic locking:** Matching rooms are locked before availability checks to coordinate concurrent booking requests.
- **Exact capacity matching:** Requested beds and room capacity must match exactly.
- **Read-only admin:** Room and booking records are displayed without allowing direct administrative modifications that could bypass service-level business rules.

## Limitations and Future Improvements

The core functional requirements of the technical assignment have been implemented. All 79 automated tests passed in the local PostgreSQL environment.

The following improvements were intentionally deferred to prioritize the core requirements, correctness, and automated testing within the available time.

| Limitation | Proposed Approach |
|---|---|
| Database-level overlap prevention | Implement a PostgreSQL exclusion constraint using `TSTZRANGE` and the `btree_gist` extension to prevent overlapping bookings even when the service layer is bypassed. |
| Locking granularity | Evaluate alternative room allocation strategies to reduce unnecessary row locking while preserving booking consistency. |
| Authentication and authorization | Introduce authentication and role-based permissions, restricting room management to authorized administrators and associating bookings with authenticated users. |
| Concurrent room label conflicts | Handle database integrity errors caused by concurrent requests attempting to create or update rooms with identical labels. |
| Error response consistency | Introduce a standardized error response format and use HTTP 409 Conflict where appropriate. |
| Docker support | Provide a Dockerfile and Docker Compose configuration for reproducible application and database environments. |
| API documentation | Integrate OpenAPI documentation using drf-spectacular to provide interactive API documentation. |

### Known Limitations

- Overlap prevention relies on the booking service. Direct ORM or SQL writes can bypass this protection.
- The booking service assumes that its input has already been validated by the serializer.
- Concurrent booking requests may lock multiple matching rooms, which could reduce throughput under high load.
- The API is intended for local development and demonstration rather than production deployment.

### Potential Extensions

- Booking cancellation and modification
- Booking history and availability endpoints
- Pagination and filtering
- CI pipeline for automated testing

## Author

Matin Fekri

Developed as a backend technical assignment for Ganjeh.
