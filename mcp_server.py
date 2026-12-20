from pathlib import Path
import sqlite3
from fastmcp import FastMCP

DB_PATH = Path("data/air_quality.db")
mcp = FastMCP("AirGuard Kelas MCP Server")


def _connect() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            "Basis data sensor belum ditemukan. Jalankan 'uv run python seed_db.py' terlebih dahulu."
        )
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@mcp.tool
def list_rooms() -> dict:
    """Menampilkan daftar seluruh ruang kelas yang terdaftar lengkap dengan kapasitas, jenis ventilasi, dan kode sensor."""
    try:
        with _connect() as conn:
            rows = conn.execute(
                """
                SELECT room_code, room_name, building, capacity, ventilation_type, sensor_node
                FROM rooms
                ORDER BY room_code;
                """
            ).fetchall()
        return {
            "found": bool(rows),
            "total_rooms": len(rows),
            "rooms": [dict(r) for r in rows],
        }
    except Exception as err:
        return {"found": False, "message": f"Gagal membaca daftar ruangan: {err}"}


@mcp.tool
def get_latest_room_reading(room_code: str) -> dict:
    """Mengambil 1 data pembacaan sensor kualitas udara paling terbaru (suhu, kelembapan, CO2, PM2.5, waktu) untuk kode ruangan tertentu seperti R-301, R-302, atau R-303."""
    code = (room_code or "").strip().upper()
    if not code:
        return {
            "found": False,
            "message": "Kode ruangan tidak boleh kosong. Panggil list_rooms untuk melihat daftar ruangan tersedia.",
        }
    try:
        with _connect() as conn:
            row = conn.execute(
                """
                SELECT r.room_code, r.room_name, r.building, r.capacity, r.ventilation_type, r.sensor_node,
                       a.recorded_at, a.temperature_c, a.humidity_pct, a.co2_ppm, a.pm25_ug_m3
                FROM air_quality_readings a
                JOIN rooms r ON r.room_code = a.room_code
                WHERE UPPER(a.room_code) = ?
                ORDER BY a.recorded_at DESC
                LIMIT 1;
                """,
                (code,),
            ).fetchone()

            if not row:
                avail = [
                    r["room_code"]
                    for r in conn.execute("SELECT room_code FROM rooms ORDER BY room_code;").fetchall()
                ]
                return {
                    "found": False,
                    "room_code": code,
                    "available_rooms": avail,
                    "message": f"Data sensor untuk ruangan '{code}' tidak ditemukan di basis data.",
                }

        return {"found": True, "reading": dict(row)}
    except Exception as err:
        return {"found": False, "message": f"Gagal membaca data terbaru ruangan '{code}': {err}"}


@mcp.tool
def get_room_summary(room_code: str, hours: int = 6) -> dict:
    """Merangkum statistik rata-rata, minimum, dan maksimum (suhu, kelembapan, CO2, PM2.5) untuk kode ruangan tertentu dalam rentang N jam terakhir (1 hingga 168 jam)."""
    code = (room_code or "").strip().upper()
    if not code:
        return {"found": False, "message": "Kode ruangan tidak boleh kosong."}
    if isinstance(hours, bool) or not isinstance(hours, int) or hours < 1 or hours > 168:
        return {
            "found": False,
            "message": "Parameter 'hours' tidak valid; harus berupa bilangan bulat antara 1 hingga 168 jam.",
        }
    try:
        with _connect() as conn:
            row = conn.execute(
                """
                WITH latest AS (
                    SELECT MAX(recorded_at) AS max_ts
                    FROM air_quality_readings
                    WHERE UPPER(room_code) = ?
                )
                SELECT COUNT(*) AS total_readings,
                       ROUND(AVG(temperature_c), 2) AS avg_temp_c,
                       MIN(temperature_c) AS min_temp_c,
                       MAX(temperature_c) AS max_temp_c,
                       ROUND(AVG(humidity_pct), 2) AS avg_humidity_pct,
                       ROUND(AVG(co2_ppm), 1) AS avg_co2_ppm,
                       MIN(co2_ppm) AS min_co2_ppm,
                       MAX(co2_ppm) AS max_co2_ppm,
                       ROUND(AVG(pm25_ug_m3), 2) AS avg_pm25_ug_m3,
                       MIN(recorded_at) AS window_start,
                       MAX(recorded_at) AS window_end
                FROM air_quality_readings, latest
                WHERE UPPER(room_code) = ?
                  AND latest.max_ts IS NOT NULL
                  AND datetime(recorded_at) >= datetime(latest.max_ts, '-' || ? || ' hours');
                """,
                (code, code, hours),
            ).fetchone()

            if not row or row["total_readings"] == 0:
                avail = [
                    r["room_code"]
                    for r in conn.execute("SELECT room_code FROM rooms ORDER BY room_code;").fetchall()
                ]
                return {
                    "found": False,
                    "room_code": code,
                    "available_rooms": avail,
                    "message": f"Ringkasan data untuk ruangan '{code}' tidak tersedia di basis data.",
                }

        return {
            "found": True,
            "room_code": code,
            "hours": hours,
            "summary": dict(row),
        }
    except Exception as err:
        return {"found": False, "message": f"Gagal merangkum data ruangan '{code}': {err}"}


if __name__ == "__main__":
    # Standar MCP 2026-07-28: Streamable HTTP stateless pada http://127.0.0.1:8000/mcp
    mcp.run(transport="http", host="127.0.0.1", port=8000, stateless_http=True)