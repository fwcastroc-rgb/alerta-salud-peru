import json
import os
from datetime import datetime, timezone, timedelta
import requests

CACHE_DIR = os.path.join("engine", "cache")
os.makedirs(CACHE_DIR, exist_ok=True)

CDC_DAILY_ENDPOINT = os.getenv("CDC_DAILY_URL", "https://app7.dge.gob.pe/maps/sala_dengue/data_diaria.json")


def run():
    pulse_file = os.path.join(CACHE_DIR, "cdc_daily_pulse.json")
    lima_tz = timezone(timedelta(hours=-5))
    now_lima = datetime.now(lima_tz).strftime("%d/%m/%Y %H:%M")

    try:
        resp = requests.get(CDC_DAILY_ENDPOINT, timeout=25)
        resp.raise_for_status()
        raw = resp.json()
        payload = {"corte_hora": now_lima, "fuente_activa": True, "registros": raw}
        with open(pulse_file, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print(f"Pulso diario CDC capturado: {now_lima}")
        return
    except Exception as exc:
        print(f"Aviso pulso diario CDC (usando ultimo corte valido): {exc}")

    if not os.path.exists(pulse_file):
        with open(pulse_file, "w", encoding="utf-8") as f:
            json.dump({"corte_hora": now_lima, "fuente_activa": False, "registros": {}}, f, indent=2)


if __name__ == "__main__":
    run()
