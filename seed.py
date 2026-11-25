"""Standalone seed command: install the schema, seed the demo data, then exit.

The seed never starts the HTTP server: a seed that serves would hold the app
port and the real launch would die with "Address already in use".
"""

from app.seed import seed_database

if __name__ == "__main__":
    seed_database()
