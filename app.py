import os
from datetime import datetime

from flask import (
    Flask, flash, jsonify, redirect,
    render_template, request, url_for
)
from sqlalchemy import (
    Column, Float, Integer, MetaData, String,
    Table, create_engine, inspect, select
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-development-key")

# Use SQLite locally. Later, DATABASE_URL will point to Supabase PostgreSQL.
database_url = os.environ.get("DATABASE_URL", "sqlite:///accessibility.db")

# Supabase may provide a URL beginning with postgres:// or postgresql://.
if database_url.startswith("postgres://"):
    database_url = database_url.replace(
        "postgres://", "postgresql+psycopg://", 1
    )
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://", "postgresql+psycopg://", 1
    )

engine_options = {"pool_pre_ping": True}

if database_url.startswith("sqlite"):
    engine_options["connect_args"] = {"check_same_thread": False}

engine = create_engine(database_url, **engine_options)

metadata = MetaData()

reports_table = Table(
    "reports",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("place", String, nullable=False),
    Column("category", String, nullable=False),
    Column("details", String, nullable=False),
    Column("status", String, nullable=False),
    Column("created_at", String, nullable=False),
    Column("latitude", Float),
    Column("longitude", Float),
)


def initialize_database():
    metadata.create_all(engine)

    # Add map columns to an older local database if they are missing.
    existing_columns = {
        column["name"] for column in inspect(engine).get_columns("reports")
    }

    with engine.begin() as connection:
        if "latitude" not in existing_columns:
            connection.exec_driver_sql(
                "ALTER TABLE reports ADD COLUMN latitude FLOAT"
            )

        if "longitude" not in existing_columns:
            connection.exec_driver_sql(
                "ALTER TABLE reports ADD COLUMN longitude FLOAT"
            )


initialize_database()


@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        place = request.form.get("place", "").strip()
        category = request.form.get("category", "").strip()
        details = request.form.get("details", "").strip()

        try:
            latitude = float(request.form.get("latitude", ""))
            longitude = float(request.form.get("longitude", ""))
        except (TypeError, ValueError):
            latitude = None
            longitude = None

        if not place or not category or not details:
            flash("Please complete all the fields.")
        elif latitude is None or longitude is None:
            flash("Please click the map to choose the report location.")
        else:
            with engine.begin() as connection:
                connection.execute(
                    reports_table.insert().values(
                        place=place,
                        category=category,
                        details=details,
                        status="Needs verification",
                        created_at=datetime.now().strftime(
                            "%Y-%m-%d %H:%M:%S"
                        ),
                        latitude=latitude,
                        longitude=longitude,
                    )
                )

            flash("Report submitted with its map location. Thanks!")
            return redirect(url_for("home"))

    with engine.connect() as connection:
        rows = connection.execute(
            select(reports_table).order_by(reports_table.c.id.desc())
        ).mappings().all()

    reports = [dict(row) for row in rows]
    return render_template("index.html", reports=reports)


@app.route("/api/reports")
def api_reports():
    query = (
        select(
            reports_table.c.place,
            reports_table.c.category,
            reports_table.c.details,
            reports_table.c.latitude,
            reports_table.c.longitude,
        )
        .where(
            reports_table.c.latitude.is_not(None),
            reports_table.c.longitude.is_not(None),
        )
    )

    with engine.connect() as connection:
        rows = connection.execute(query).mappings().all()

    return jsonify([dict(row) for row in rows])


if __name__ == "__main__":
    app.run(debug=True)