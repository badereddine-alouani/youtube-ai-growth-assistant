# youtube-growth-assistant

Backend for YouTube Growth Assistant project.

## Setup

1. Copy `.env.example` to `.env` and fill in your credentials:
   ```bash
   cp .env.example .env
   ```

2. Start the services using Docker Compose:
   ```bash
   docker-compose up --build
   ```

3. The API will be available at http://localhost:8000. You can check the health endpoint at http://localhost:8000/health.
