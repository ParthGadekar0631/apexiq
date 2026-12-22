"""Generate local Compose credentials once, without printing them."""

import secrets
from pathlib import Path

if __name__ == "__main__" and not Path(".env").exists():
    with Path(".env").open("x") as file:
        file.write("POSTGRES_PASSWORD=" + secrets.token_urlsafe(32) + "\nAPEX_PORT=15482\n")
