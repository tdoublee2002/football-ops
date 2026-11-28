# Football Ops

A private football session and booking management platform.

Product name: ไอ้ลัค (working title).

## Technology Stack

- Frontend: Next.js, TypeScript, Tailwind CSS, pnpm
- Backend: FastAPI, Python 3.14, uv
- Database: PostgreSQL (Supabase)
- Authentication: Supabase Auth with Facebook OAuth
- Hosting: Vercel and Railway

## Prerequisites

- Node.js 24.x
- pnpm 12.9.1
- Python 3.14
- uv
- Make

## Getting Started

```bash
make install
```

Copy the environment variable templates and configure the required values when available.

```bash
cp frontend/.env.example frontend/.env.local
cp backend/.env.example backend/.env
```

Start the frontend and backend in separate terminals.

```bash
make dev-fe
make dev-be
```

- Frontend: http://localhost:3000
- Backend: http://localhost:8000
- API documentation: http://localhost:8000/docs

## Quality Checks

```bash
make check
```

## Project Structure

- `frontend/` - Next.js application
- `backend/` - FastAPI application
- `docs/` - Product and technical specifications (planned)

## Project Status

Initial project foundation. Business features are not yet implemented.
