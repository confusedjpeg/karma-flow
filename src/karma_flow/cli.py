from __future__ import annotations

import argparse

from .config import Config
from .db import bootstrap, connect
from .server import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Karma Flow MCP server")
    parser.add_argument("--mongodb-uri", default=None,
                        help="MongoDB URI (default: $KARMA_FLOW_MONGODB_URI or mongodb://localhost:27017/karma-flow)")
    args = parser.parse_args()
    config = Config(args.mongodb_uri)
    client = connect(config)
    db = client[config.database_name]
    bootstrap(db)
    server = create_server(db)
    server.run()


if __name__ == "__main__":
    main()
