# Arbitrage MCP

Arbitrage MCP is a scaffold for building a multi-chain protocol arbitrage system. It provides
initial project structure, configuration management, structured logging, and basic tooling to
bootstrap further development.

## Features

- Python 3.10+ project managed with Poetry
- Environment-driven configuration using `pydantic-settings`
- Structured JSON logging
- Async event bus skeleton
- Tooling via `Makefile` (`lint`, `typecheck`, `test`, etc.)
- Docker image for containerized deployment
- Pre-commit hooks for linting and type checking

## Quick Start

### Prerequisites

- Python 3.10+
- [Poetry](https://python-poetry.org/docs/) 1.7+
- Docker (optional, for container workflows)

### Setup

```bash
# Install dependencies
make install

# (Optional) Install pre-commit hooks
make dev
```

Copy the environment template and fill in your credentials:

```bash
cp .env.example .env
```

Update `.env` with the necessary API keys and Web3 settings.

### Running the Application

```bash
make run
```

You should see JSON-formatted logs indicating the service has started. Alternatively, you can run
within the Poetry environment without the `Makefile`:

```bash
poetry run python -m src.main
```

### Tooling

- `make lint` – Run Ruff linting
- `make typecheck` – Run mypy typing checks
- `make test` – Execute the pytest suite
- `make format` – Format code via Black and Ruff

### Docker

Build the Docker image and run the container:

```bash
make docker-build
make docker-run
```

> **Note:** Building the Docker image requires network access to download Python dependencies.

### Running Tests

```bash
make test
```

## Project Structure

```
.
├── Dockerfile
├── Makefile
├── README.md
├── pyproject.toml
├── src
│   ├── __init__.py
│   ├── core
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── events.py
│   │   └── logging.py
│   └── main.py
└── tests
    ├── __init__.py
    ├── test_config.py
    └── test_events.py
```

## Contributing

Use the provided `Makefile` targets and pre-commit hooks to maintain code quality. Run `make lint`,
`make typecheck`, and `make test` before submitting changes.
