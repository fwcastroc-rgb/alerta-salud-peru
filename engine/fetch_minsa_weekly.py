import json
import os
import requests
import pandas as pd

CACHE_DIR = os.path.join("engine", "cache")
os.makedirs(CACHE_DIR, exist_ok=True)

MINSA_OPEN_DATA_CSV = os.getenv(
    "MINSA_CSV_URL",
    "https://www.datosabiertos.gob.pe/sites/default/files/datos_abiertos_vigilancia_dengue.csv"
)


def run():
    base_file = os.path.join(CACHE_DIR, "minsa_weekly_base.json")
    try:
        resp = requests.get(MINSA_OPEN_DATA_CSV, timeout=30)
        resp.raise_for_status()
        with open(os.path.join(CACHE_DIR, "minsa_raw.csv"), "wb") as f:
            f.write(resp.content)

        df = pd.read_csv(os.path.join(CACHE_DIR, "minsa_raw.csv"), sep=None, engine="python", dtype={"ubigeo": str})
        df.columns = [c.strip().lower() for c in df.columns]

        if "ubigeo" in df.columns and "ano" in df.columns and "semana" in df.columns:
            df["ubigeo"] = df["ubigeo"].str.zfill(6)
            grouped = df.groupby(["ubigeo", "ano", "semana"]).size().reset_index(name="casos")
            quartiles = {}
            for ubigeo, grp in grouped.groupby("ubigeo"):
                q25, q50, q75 = grp["casos"].quantile([0.25, 0.50, 0.75]).tolist()
                quartiles[ubigeo] = {"q25": float(q25), "q50": float(q50), "q75": float(q75)}

            with open(base_file, "w", encoding="utf-8") as f:
                json.dump(quartiles, f, ensure_ascii=False, indent=2)
            print(f"Base semanal MINSA actualizada: {len(quartiles)} distritos.")
            return
    except Exception as exc:
        print(f"Aviso ingesta MINSA (se mantiene respaldo vigente): {exc}")

    if not os.path.exists(base_file):
        with open(base_file, "w", encoding="utf-8") as f:
            json.dump({}, f)


if __name__ == "__main__":
    run()
