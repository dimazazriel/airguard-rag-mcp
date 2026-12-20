from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3

DB_PATH = Path("data/air_quality.db")

ROOMS = [
    ("R-301", "Lab AIoT & Robotika", "Gedung FIK Lt. 3", 30, "AC Split + Exhaust Fan", "ESP32-SCD40-01"),
    ("R-302", "Ruang Kuliah Teori B", "Gedung FIK Lt. 3", 45, "AC Split (Jendela Tertutup)", "ESP32-SCD40-02"),
    ("R-303", "Studio Riset Data", "Gedung FIK Lt. 3", 20, "AC Split + Ventilasi Silang", "ESP32-SCD40-03"),
]

# 8 pembacaan per jam (08.00 - 15.00 WIB, 20 Des 2026) -> (suhu_c, kelembapan_pct, co2_ppm, pm25_ug_m3)
PROFILES = {
    "R-301": [
        (24.0, 49.0, 620, 9.5), (24.1, 49.5, 645, 10.1), (24.3, 50.0, 670, 10.4), (24.4, 50.5, 690, 11.0),
        (24.5, 51.0, 710, 11.4), (24.6, 51.2, 725, 11.8), (24.5, 50.8, 705, 11.2), (24.4, 50.2, 685, 10.8),
    ],
    "R-302": [
        (25.2, 56.0, 780, 14.2), (25.8, 58.0, 860, 16.5), (26.3, 60.5, 950, 19.0), (26.8, 62.0, 1040, 21.8),
        (27.1, 63.5, 1130, 24.1), (27.5, 64.8, 1210, 26.5), (27.7, 65.4, 1270, 28.0), (27.9, 66.0, 1320, 29.4),
    ],
    "R-303": [
        (21.4, 38.0, 510, 7.2), (21.3, 37.5, 520, 7.5), (21.2, 36.8, 535, 7.8), (21.1, 36.0, 540, 8.0),
        (21.0, 35.5, 550, 8.1), (20.9, 35.0, 555, 8.4), (20.9, 34.5, 545, 8.2), (20.8, 34.0, 530, 7.9),
    ],
}


def seed() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS rooms (
                room_code TEXT PRIMARY KEY,
                room_name TEXT NOT NULL,
                building TEXT NOT NULL,
                capacity INTEGER NOT NULL,
                ventilation_type TEXT NOT NULL,
                sensor_node TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS air_quality_readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sample_key TEXT UNIQUE NOT NULL,
                room_code TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                temperature_c REAL NOT NULL,
                humidity_pct REAL NOT NULL,
                co2_ppm INTEGER NOT NULL,
                pm25_ug_m3 REAL NOT NULL,
                FOREIGN KEY (room_code) REFERENCES rooms(room_code)
            );

            CREATE INDEX IF NOT EXISTS idx_aq_room_time
            ON air_quality_readings (room_code, recorded_at DESC);
            """
        )

        conn.executemany(
            """
            INSERT INTO rooms (room_code, room_name, building, capacity, ventilation_type, sensor_node)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(room_code) DO UPDATE SET
                room_name = excluded.room_name,
                building = excluded.building,
                capacity = excluded.capacity,
                ventilation_type = excluded.ventilation_type,
                sensor_node = excluded.sensor_node;
            """,
            ROOMS,
        )

        wib = timezone(timedelta(hours=7))
        anchor = datetime(2026, 12, 20, 15, 0, 0, tzinfo=wib)

        for room_code, series in PROFILES.items():
            for idx, (temp, hum, co2, pm25) in enumerate(series):
                recorded_at = (anchor - timedelta(hours=(len(series) - 1 - idx))).isoformat()
                sample_key = f"{room_code}_h{idx:02d}"
                conn.execute(
                    """
                    INSERT INTO air_quality_readings (
                        sample_key, room_code, recorded_at,
                        temperature_c, humidity_pct, co2_ppm, pm25_ug_m3
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(sample_key) DO UPDATE SET
                        recorded_at = excluded.recorded_at,
                        temperature_c = excluded.temperature_c,
                        humidity_pct = excluded.humidity_pct,
                        co2_ppm = excluded.co2_ppm,
                        pm25_ug_m3 = excluded.pm25_ug_m3;
                    """,
                    (sample_key, room_code, recorded_at, temp, hum, co2, pm25),
                )

        conn.commit()
        total_rooms = conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0]
        total_rows = conn.execute("SELECT COUNT(*) FROM air_quality_readings").fetchone()[0]
        print(f"Seeder sukses! Tersimpan {total_rooms} ruangan dan {total_rows} baris pembacaan di {DB_PATH}.")


if __name__ == "__main__":
    seed()