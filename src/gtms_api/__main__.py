from __future__ import annotations

import argparse

import uvicorn

from .app import build_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the GTMS prototype parity web app")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    parser.add_argument("--db", default=None, help="Path to the GTMS backbone SQLite database")
    parser.add_argument("--state", default=None, help="Path to the supplemental API state JSON file")
    parser.add_argument("--ai-config", default=None, help="Path to the shared AI service config JSON file")
    args = parser.parse_args(argv)

    app = build_app(db_path=args.db, state_path=args.state, ai_config_path=args.ai_config)
    status = getattr(app.state, "ai_service_status", {})
    print(f"AI deployment: {status.get('deployment')} (valid={status.get('validDeployment')})")
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
