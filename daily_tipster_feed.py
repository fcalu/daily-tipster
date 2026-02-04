import requests
from datetime import datetime, timedelta, timezone

# =========================================================
# CONFIG API
# =========================================================
BASE_URL = "https://sportia-api.onrender.com/api/v1"
PREDICT_URL = f"{BASE_URL}/ai/predict"

MATCHES_URLS = {
    "soccer": f"{BASE_URL}/matches/upcoming?sport=soccer",
    "nba": f"{BASE_URL}/matches/upcoming?sport=nba"
}

# =========================================================
# UTIL
# =========================================================
def safe_float(v, default=0.0):
    try:
        return float(v)
    except:
        return default

# =========================================================
# FECHAS
# =========================================================
def get_target_dates():
    today = datetime.now(timezone.utc).date()
    tomorrow = today + timedelta(days=1)
    return {today, tomorrow}

# =========================================================
# MATCHES
# =========================================================
def get_matches_all():
    all_matches = []
    for sport, url in MATCHES_URLS.items():
        try:
            r = requests.get(url, timeout=10)
            r.raise_for_status()
            matches = r.json() or []
            for m in matches:
                m["sport"] = sport
            all_matches.extend(matches)
        except Exception as e:
            print(f"⚠️ Error cargando {sport}: {e}")
    return all_matches

# =========================================================
# IA PREDICT
# =========================================================
def get_prediction(match):
    sport_api = "basketball" if match["sport"] == "nba" else match["sport"]

    payload = {
        "sport": sport_api,
        "league": match.get("league"),
        "event_id": match.get("event_id"),
        "home_team": match.get("home"),
        "away_team": match.get("away")
    }

    try:
        res = requests.post(PREDICT_URL, json=payload, timeout=15)
        return res.json() if res.status_code == 200 else None
    except:
        return None

# =========================================================
# NBA CONTEXTO
# =========================================================
def nba_context_boost(prop, data):
    odds = data.get("odds") or {}
    total = safe_float(odds.get("over_under"), 220)

    if total > 232 and prop["type"] in ["Points", "Assists"]:
        prop["edge"] *= 1.08
    if total < 218 and prop["type"] == "Rebounds":
        prop["edge"] *= 1.05

    return prop

# =========================================================
# EXTRAER PROPS — MODO TIPSTER PRO
# =========================================================
def extract_player_props(data, sport):
    props_found = []

    for p in data.get("player_props") or []:
        try:
            edge = safe_float(p.get("edge_over"))
            confidence = safe_float(p.get("confidence"))
            validated = (p.get("model_validation") or {}).get("edge_validated")
            minutes = safe_float(p.get("projected_minutes"))

            # 🏀 FILTRO NBA MINUTOS
            if sport == "nba":
                if minutes < 15:
                    continue

            # 🎯 EDGE REAL
            if edge > 0.01 and confidence >= 55 and validated:

                # 📈 BOOST POR MINUTOS NBA
                if sport == "nba":
                    if minutes >= 28:
                        edge *= 1.15
                    elif minutes >= 22:
                        edge *= 1.08
                    elif minutes >= 15:
                        edge *= 1.03

                prop_obj = {
                    "player": p.get("name", "Player"),
                    "type": p.get("type", "Prop"),
                    "line": p.get("line", 0),
                    "projection": round(safe_float((p.get("projection_model") or {}).get("mean")), 2),
                    "edge": round(edge * 100, 2),
                    "confidence": confidence,
                    "sport": sport,
                    "tier": p.get("bet_tier", "INFO"),
                    "is_active": p.get("is_active", False),
                    "minutes": round(minutes, 1)
                }

                if sport == "nba":
                    prop_obj = nba_context_boost(prop_obj, data)

                props_found.append(prop_obj)

        except:
            continue

    return sorted(props_found, key=lambda x: x["edge"], reverse=True)[:3]

# =========================================================
# PICK SOCCER
# =========================================================
def build_soccer_pick(data):
    odds = data.get("odds") or {}
    home_ml = safe_float(odds.get("home_moneyline"))
    total = safe_float(odds.get("over_under"), 2.5)

    if home_ml <= -150 and total >= 2.5:
        return "Victoria Local + Over 1.5", "Favorito ofensivo"
    elif home_ml <= -150:
        return "Victoria Local", "Local dominante"
    return "Over 2.5 Goles", "Juego abierto"

# =========================================================
# MAIN
# =========================================================
def generate_daily_feed():
    target_dates = get_target_dates()
    matches = get_matches_all()

    print("="*60)
    print("🚀 SPORTIA AI TIPSTER PRO - EDGE MODE")
    print("="*60)

    for match in matches:
        try:
            match_date = datetime.fromisoformat(match.get("start_time","").replace("Z","+00:00")).date()
            if match_date not in target_dates:
                continue
        except:
            continue

        data = get_prediction(match)
        if not data:
            continue

        print(f"\n🏟️ {match.get('home')} vs {match.get('away')} ({match.get('sport').upper()})")

        if match["sport"] == "soccer":
            pick, reason = build_soccer_pick(data)
            print(f"   🎯 PICK: {pick} | {reason}")

        props = extract_player_props(data, match["sport"])

        for prop in props:
            emoji = "🏀" if prop["sport"] == "nba" else "⚽"
            status = "✅ ACTIVO" if prop["is_active"] else "❌ DUDA"
            print(
                f"   {emoji} {prop['player']} - {prop['type']} ({prop['tier']})\n"
                f"      Min: {prop['minutes']} | Línea: {prop['line']} | IA: {prop['projection']}\n"
                f"      EDGE: {prop['edge']}% | Conf: {prop['confidence']} | {status}"
            )

# =========================================================
if __name__ == "__main__":
    generate_daily_feed()
