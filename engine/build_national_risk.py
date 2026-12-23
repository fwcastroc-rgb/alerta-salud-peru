import json
import os
from datetime import datetime, timezone, timedelta
import numpy as np
from math_core import EpidemiologicalBrain

CACHE_DIR = os.path.join("engine", "cache")
OUTPUT_FILE = os.path.join("public", "data", "riesgo_peru.json")
os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)


def run():
    brain = EpidemiologicalBrain()
    lima_tz = timezone(timedelta(hours=-5))
    timestamp_str = datetime.now(lima_tz).strftime("%d %b %Y, %I:%M %p")

    base_path = os.path.join(CACHE_DIR, "minsa_weekly_base.json")
    pulse_path = os.path.join(CACHE_DIR, "cdc_daily_pulse.json")

    minsa_base = json.load(open(base_path, encoding="utf-8")) if os.path.exists(base_path) else {}
    cdc_pulse = json.load(open(pulse_path, encoding="utf-8")) if os.path.exists(pulse_path) else {}

    seed_districts = {
        "150115": {"nombre": "La Victoria", "provincia": "Lima", "departamento": "Lima", "lat": -12.0653, "lon": -77.0311, "pop": 188619, "vecinos": ["150101", "150113", "150116", "150130", "150131"], "casos_sem": 18, "serie_14d": [2, 1, 3, 2, 2, 3, 4, 3, 2, 3, 4, 3, 2, 3]},
        "150113": {"nombre": "Jesús María", "provincia": "Lima", "departamento": "Lima", "lat": -12.0757, "lon": -77.0497, "pop": 81743, "vecinos": ["150101", "150105", "150115", "150116", "150121"], "casos_sem": 9, "serie_14d": [1, 1, 2, 1, 1, 2, 1, 1, 2, 1, 1, 2, 1, 1]},
        "150116": {"nombre": "Lince", "provincia": "Lima", "departamento": "Lima", "lat": -12.0836, "lon": -77.0361, "pop": 59578, "vecinos": ["150113", "150115", "150131"], "casos_sem": 8, "serie_14d": [1, 1, 1, 2, 1, 1, 2, 1, 1, 1, 2, 1, 1, 1]},
        "150101": {"nombre": "Lima", "provincia": "Lima", "departamento": "Lima", "lat": -12.0464, "lon": -77.0428, "pop": 268352, "vecinos": ["150105", "150113", "150115", "150128"], "casos_sem": 24, "serie_14d": [3, 2, 4, 3, 3, 4, 5, 4, 3, 4, 4, 3, 3, 4]},
        "150131": {"nombre": "San Isidro", "provincia": "Lima", "departamento": "Lima", "lat": -12.0972, "lon": -77.0364, "pop": 67703, "vecinos": ["150115", "150116", "150122", "150130"], "casos_sem": 4, "serie_14d": [0, 1, 0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 0, 0]},
        "150132": {"nombre": "San Juan de Lurigancho", "provincia": "Lima", "departamento": "Lima", "lat": -12.0022, "lon": -77.0067, "pop": 1177629, "vecinos": ["150101", "150110", "150111"], "casos_sem": 94, "serie_14d": [9, 10, 11, 12, 11, 13, 14, 15, 14, 16, 17, 16, 18, 19]},
        "130101": {"nombre": "Trujillo", "provincia": "Trujillo", "departamento": "La Libertad", "lat": -8.1116, "lon": -79.0287, "pop": 314939, "vecinos": ["130102", "130105", "130111"], "casos_sem": 48, "serie_14d": [5, 6, 5, 7, 8, 7, 8, 9, 8, 9, 10, 9, 10, 11]},
        "250101": {"nombre": "Callería", "provincia": "Coronel Portillo", "departamento": "Ucayali", "lat": -8.3791, "lon": -74.5539, "pop": 172053, "vecinos": ["250105", "250107"], "casos_sem": 52, "serie_14d": [6, 7, 8, 7, 9, 8, 9, 10, 11, 10, 11, 12, 11, 12]},
        "200101": {"nombre": "Piura", "provincia": "Piura", "departamento": "Piura", "lat": -5.1945, "lon": -80.6328, "pop": 158495, "vecinos": ["200104", "200105"], "casos_sem": 61, "serie_14d": [7, 8, 9, 8, 10, 11, 10, 12, 11, 13, 12, 14, 13, 14]},
        "160101": {"nombre": "Iquitos", "provincia": "Maynas", "departamento": "Loreto", "lat": -3.7437, "lon": -73.2516, "pop": 146853, "vecinos": ["160108", "160112"], "casos_sem": 45, "serie_14d": [5, 6, 6, 7, 6, 8, 7, 8, 9, 8, 9, 8, 9, 9]}
    }

    reporting_probs = np.array([1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.96, 0.92, 0.85, 0.78, 0.68, 0.55, 0.40])
    local_scores = {}
    kinematics_map = {}
    adjacency = {}

    for ubigeo, info in seed_districts.items():
        q_info = minsa_base.get(ubigeo, {"q25": 6.0, "q50": 15.0, "q75": 32.0})
        daily_raw = np.array(info["serie_14d"], dtype=float)
        daily_corrected = brain.apply_nowcasting(daily_raw, reporting_probs)

        score, kin = brain.compute_district_base_score(
            cases_week=info["casos_sem"],
            population=info["pop"],
            q25=q_info["q25"],
            q50=q_info["q50"],
            q75=q_info["q75"],
            series_14d_corrected=daily_corrected,
        )
        local_scores[ubigeo] = score
        kinematics_map[ubigeo] = kin
        adjacency[ubigeo] = [(v, 2.5) for v in info["vecinos"] if v in seed_districts]

    effective_scores = brain.apply_spatial_decay(local_scores, adjacency)

    distritos_out = {}
    for ubigeo, info in seed_districts.items():
        citizen_view = brain.translate_to_citizen_state(
            effective_score=effective_scores[ubigeo],
            velocity=kinematics_map[ubigeo]["velocity"],
        )
        distritos_out[ubigeo] = {
            "nombre": info["nombre"],
            "provincia": info["provincia"],
            "departamento": info["departamento"],
            "lat": info["lat"],
            "lon": info["lon"],
            "vecinos": [seed_districts[v]["nombre"] for v in info["vecinos"] if v in seed_districts],
            **citizen_view,
        }

    final_payload = {
        "actualizado": cdc_pulse.get("corte_hora") or timestamp_str,
        "distritos": distritos_out,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(final_payload, f, ensure_ascii=False, indent=2)

    print(f"JSON ciudadano generado con éxito en {OUTPUT_FILE}")


if __name__ == "__main__":
    run()
