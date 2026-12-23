import numpy as np
from typing import Dict, List, Tuple


class EpidemiologicalBrain:
    """
    Motor matemático invisible de Alerta Salud Perú.
    Integra: Canal Endémico, Nowcasting, Polinomios Locales (v, a),
    Decaimiento Espacial por Vecindad y Proyección Amortiguada a 7 días.
    """

    def __init__(
        self,
        beta_urban: float = 0.35,
        decay_lambda: float = 0.12,
        damping_gamma: float = 0.25,
        min_theta: float = 0.25,
    ):
        self.beta_urban = beta_urban
        self.decay_lambda = decay_lambda
        self.damping_gamma = damping_gamma
        self.min_theta = min_theta

    def apply_nowcasting(self, daily_cases: np.ndarray, reporting_probs: np.ndarray) -> np.ndarray:
        safe_probs = np.clip(reporting_probs, self.min_theta, 1.0)
        return daily_cases / safe_probs

    def endemic_channel_score(self, current_rate: float, q25: float, q50: float, q75: float) -> float:
        if q75 <= 0:
            return 20.0 if current_rate == 0 else 65.0
        if current_rate < q25:
            return 25.0 * (current_rate / max(q25, 1e-6))
        elif current_rate < q50:
            return 25.0 + 25.0 * ((current_rate - q25) / max(q50 - q25, 1e-6))
        elif current_rate < q75:
            return 50.0 + 25.0 * ((current_rate - q50) / max(q75 - q50, 1e-6))
        else:
            excess = min((current_rate - q75) / max(q75, 1e-6), 1.0)
            return 75.0 + 25.0 * excess

    def polynomial_kinematics(self, series_14d: np.ndarray, horizon_days: int = 7) -> Dict[str, float]:
        n = len(series_14d)
        t = np.arange(-(n - 1), 1, dtype=float)
        X = np.column_stack([np.ones(n), t, t**2, t**3])
        ridge_penalty = np.diag([0.0, 0.5, 2.0, 5.0])
        coeffs = np.linalg.solve(X.T @ X + ridge_penalty, X.T @ series_14d)

        a0, a1, a2, _ = coeffs
        velocity = float(a1)
        acceleration = float(2 * a2)
        h = float(horizon_days)
        projected_7d = max(
            0.0,
            float(a0 + a1 * h + 0.5 * acceleration * (h**2) * np.exp(-self.damping_gamma * h)),
        )
        return {
            "smoothed_level": max(0.0, float(a0)),
            "velocity": velocity,
            "acceleration": acceleration,
            "projected_7d": projected_7d,
        }

    def compute_district_base_score(
        self,
        cases_week: int,
        population: int,
        q25: float,
        q50: float,
        q75: float,
        series_14d_corrected: np.ndarray,
    ) -> Tuple[float, Dict[str, float]]:
        pop_safe = max(population, 1000)
        raw_rate = (cases_week / pop_safe) * 100_000.0
        credibility = cases_week / (cases_week + 3.0)
        adjusted_rate = credibility * raw_rate

        base_endemic = self.endemic_channel_score(adjusted_rate, q25, q50, q75)
        kinematics = self.polynomial_kinematics(series_14d_corrected, horizon_days=7)

        norm_vel = np.tanh(kinematics["velocity"] / max(kinematics["smoothed_level"], 1.0))
        norm_acc = np.tanh(kinematics["acceleration"] / max(kinematics["smoothed_level"], 1.0))
        kinematic_shift = 12.0 * norm_vel + 6.0 * norm_acc

        local_score = float(np.clip(base_endemic + kinematic_shift, 0.0, 100.0))
        return local_score, kinematics

    def apply_spatial_decay(
        self,
        local_scores: Dict[str, float],
        adjacency_distances: Dict[str, List[Tuple[str, float]]],
    ) -> Dict[str, float]:
        effective_scores: Dict[str, float] = {}
        for ubigeo, s_i in local_scores.items():
            weighted_sum = 1.0 * s_i
            weight_total = 1.0
            for neighbor_ubigeo, dist_km in adjacency_distances.get(ubigeo, []):
                if neighbor_ubigeo in local_scores:
                    w_ij = self.beta_urban * np.exp(-self.decay_lambda * max(dist_km, 0.5))
                    weighted_sum += w_ij * local_scores[neighbor_ubigeo]
                    weight_total += w_ij
            effective_scores[ubigeo] = round(weighted_sum / weight_total, 2)
        return effective_scores

    @staticmethod
    def translate_to_citizen_state(effective_score: float, velocity: float) -> Dict[str, object]:
        if effective_score < 42.0:
            return {
                "nivel": "bajo",
                "titulo": "Riesgo Bajo",
                "resumen": (
                    "Situación controlada en tu distrito y zonas cercanas."
                    if velocity <= 0
                    else "Nivel bajo en tu zona, con leve movimiento reciente. Mantén prevención básica."
                ),
                "acciones": [
                    "Mantén tapados los recipientes donde almacenas agua en casa.",
                    "Usa repelente si visitas parques, zonas húmedas o áreas abiertas.",
                    "Revisa cada semana floreros, bandejas de macetas y bebederos de mascotas.",
                ],
            }
        elif effective_score < 72.0:
            return {
                "nivel": "precaucion",
                "titulo": "Precaución Activa",
                "resumen": (
                    "Se registran casos en tu distrito o distritos vecinos. Refuerza tus cuidados hoy."
                    if velocity >= 0
                    else "Casos activos en el entorno, aunque con tendencia a estabilizarse."
                ),
                "acciones": [
                    "Aplica repelente en brazos y piernas durante el día, especialmente mañana y tarde.",
                    "Elimina hoy cualquier objeto con agua estancada en patios, techos o balcones.",
                    "Si tienes fiebre, dolor detrás de los ojos o dolor abdominal, no te automediques.",
                ],
            }
        else:
            return {
                "nivel": "alerta",
                "titulo": "Alerta Alta",
                "resumen": "Transmisión activa en tu zona y alrededores. Extrema las medidas de protección.",
                "acciones": [
                    "Usa repelente cada 4 horas y ropa ligera que cubra brazos y piernas.",
                    "Revisa y escobilla hoy todos los depósitos de agua de tu vivienda.",
                    "Ante fiebre, dolor abdominal intenso o vómitos, acude de inmediato al centro de salud.",
                ],
            }
