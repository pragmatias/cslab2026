"""Superset settings for the cslab lab: local, single user, never for production."""
import os

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
SQLALCHEMY_DATABASE_URI = (
    f"postgresql+psycopg2://superset_app:{os.environ['SUPERSET_DB_PASSWORD']}@localhost:5432/superset_meta")
WTF_CSRF_ENABLED = False  # the lab drives the REST API from a script, without a browser session
TALISMAN_ENABLED = False  # no HTTPS in front of the lab
