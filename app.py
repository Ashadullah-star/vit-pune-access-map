import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify

app = Flask(__name__)
app.secret_key = "campus-access-map-dev"
DATABASE = "accessibility.db"


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_db_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                place TEXT NOT NULL,
                category TEXT NOT NULL,
                details TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Needs verification',
                created_at TEXT NOT NULL DEFAULT
                    (datetime('now', 'localtime'))
            )
        """)

        # Add map coordinates to reports already in your database.
        columns = {
            row["name"] for row in
            connection.execute("PRAGMA table_info(reports)").fetchall()
        }

        if "latitude" not in columns:
            connection.execute("ALTER TABLE reports ADD COLUMN latitude REAL")

        if "longitude" not in columns:
            connection.execute("ALTER TABLE reports ADD COLUMN longitude REAL")
@app.route("/api/reports")
def api_reports():
    with get_db_connection() as connection:
        rows = connection.execute("""
            SELECT place, category, details, latitude, longitude
            FROM reports
            WHERE latitude IS NOT NULL AND longitude IS NOT NULL
        """).fetchall()

    return jsonify([dict(row) for row in rows])

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        place = request.form.get("place", "").strip()
        category = request.form.get("category", "").strip()
        details = request.form.get("details", "").strip()

        try:
            latitude = float(request.form.get("latitude", ""))
            longitude = float(request.form.get("longitude", ""))
        except ValueError:
            latitude = longitude = None

        if not place or not category or not details:
            flash("Please complete all the fields.")
        elif latitude is None or longitude is None:
            flash("Please click the map to choose the report location.")
        else:
            with get_db_connection() as connection:
                connection.execute("""
                    INSERT INTO reports
                        (place, category, details, latitude, longitude)
                    VALUES (?, ?, ?, ?, ?)
                """, (place, category, details, latitude, longitude))

            flash("Report submitted with its map location. Thanks!")
            return redirect(url_for("home"))

    with get_db_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM reports ORDER BY id DESC"
        ).fetchall()

    reports = [dict(row) for row in rows]
    return render_template("index.html", reports=reports)


if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)