import streamlit as st
import json
import os
import pandas as pd
import numpy as np
import math
import time
from datetime import datetime

st.set_page_config(page_title="JANUS ORION - Intelligence Analytique", layout="wide")
NB_ZONES = 5

st.markdown("""
    <style>
    .stApp { background-color: #0e0e0e; color: white; }
    .stButton>button { width: 100%; background-color: #1a1a1a; color: #1abc9c; border: 1px solid #1abc9c; }
    .stButton>button:hover { background-color: #1abc9c; color: black; }
    </style>
""", unsafe_allow_html=True)

st.markdown("<h1 style='color: #2e7d32; text-align: center; font-family: sans-serif;'>JANUS ORION - Dashboard de Contrôle & IA</h1>", unsafe_allow_html=True)

DATA_FILE = "data.json"
NOMS_FILE = "noms.json"
HDD_HISTORIQUE = "/media/janus_data/janus_history.jsonl"
WATERING_FILE = "waterings.json"

def load_last_waterings():
    if os.path.exists(WATERING_FILE):
        try:
            with open(WATERING_FILE, "r") as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_watering_event(nom_zone):
    data_watering = load_last_waterings()
    data_watering[nom_zone] = datetime.now().isoformat()
    with open(WATERING_FILE, "w") as f:
        json.dump(data_watering, f, indent=4)

def nom_affichage_zone(cle):
    texte = str(cle).replace("_", " ").strip()
    parties = texte.split()
    if len(parties) >= 2 and parties[-1].isdigit():
        return f"Zone {parties[-1]}"
    return texte

def cle_canonique(cle):
    texte = str(cle)
    if texte.startswith("Plante_"):
        return texte.replace("Plante_", "Zone_", 1)
    return texte

def calcul_point_de_rosee(T, H):
    if T == 0.0 or H == 0.0:
        return 0.0
    a, b = 17.27, 237.7
    alpha = ((a * T) / (b + T)) + math.log(H / 100.0)
    return round((b * alpha) / (a - alpha), 2)

def load_noms():
    if os.path.exists(NOMS_FILE):
        try:
            with open(NOMS_FILE, "r") as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_noms(noms):
    with open(NOMS_FILE, "w") as f:
        json.dump(noms, f, indent=4)

def get_current_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r") as f:
                return json.load(f)
        except:
            return None
    return None

def save_current_data(full_data):
    try:
        with open(DATA_FILE, "w") as f:
            json.dump(full_data, f, indent=4)
        return True
    except Exception as e:
        st.error(f"Erreur d'écriture data.json : {e}")
        return False

def load_historical_data():
    if not os.path.exists(HDD_HISTORIQUE):
        return pd.DataFrame(), pd.DataFrame()
    try:
        rows_env, zones_series = [], {}
        with open(HDD_HISTORIQUE, "r") as f:
            for line in f:
                if not line.strip():
                    continue
                node = json.loads(line)
                timestamp = node.get("timestamp")
                snap = node.get("data", {})
                env = snap.get("Environnement", {})
                if env and env.get("derniere_maj") != "Aucune":
                    rows_env.append({
                        "Temps": timestamp,
                        "Température (°C)": env.get("temperature", 0.0),
                        "Humidité Air (%)": env.get("humidite_air", 0.0),
                        "VPD (kPa)": env.get("vpd", 0.0)
                    })
                for nom_brut, infos in snap.get("Plantes", {}).items():
                    nom_colonne = nom_affichage_zone(cle_canonique(nom_brut))
                    zones_series.setdefault(nom_colonne, []).append({
                        "Temps": timestamp,
                        nom_colonne: infos.get("humidite_sol", 0.0)
                    })
        df_env = pd.DataFrame(rows_env)
        if not df_env.empty:
            df_env.set_index("Temps", inplace=True)
        df_zones = pd.DataFrame()
        for nom_colonne, data_list in zones_series.items():
            df_p = pd.DataFrame(data_list)
            if not df_p.empty:
                df_p.set_index("Temps", inplace=True)
                df_zones = df_p if df_zones.empty else df_zones.join(df_p, how="outer")
        return df_env, df_zones
    except:
        return pd.DataFrame(), pd.DataFrame()

def show_card(label, value, color):
    st.markdown(f"""
        <div style="background-color: #1a1a1a; padding: 20px; border-radius: 10px; border-left: 5px solid {color}; margin-bottom: 10px;">
            <h3 style="margin: 0; color: #cccccc; font-size: 14px;">{label}</h3>
            <p style="font-size: 24px; font-weight: bold; margin: 5px 0 0 0; color: {color};">{value}</p>
        </div>
    """, unsafe_allow_html=True)

data = get_current_data()
df_history_env, df_history_plantes = load_historical_data()

if data:
    env = data.get("Environnement", {})
    t_actuelle = env.get("temperature", 0.0)
    h_actuelle = env.get("humidite_air", 0.0)
    pt_rosee = calcul_point_de_rosee(t_actuelle, h_actuelle)
    statut = "🔴 RISQUE DE ROSÉE" if (t_actuelle - pt_rosee) < 2.0 else "🟢 Air Sain (Sec)"

    st.markdown("<h2 style='color: #cccccc; font-size: 18px;'>🌍 Métriques Environnementales & IA Analytique</h2>", unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    with c1: show_card("Température / Humidité", f"{t_actuelle} °C | {h_actuelle} %", "#3498db")
    with c2: show_card("VPD Calculé", f"{env.get('vpd', 0.0)} kPa", "#2ecc71")
    with c3: show_card("Point de Rosée", f"{pt_rosee} °C", "#e67e22")
    with c4: show_card("Analyse Risque Maladie", statut, "#9b59b6")

    st.markdown("---")
    st.markdown("<h2 style='color: #cccccc; font-size: 18px;'>💨 Contrôle Interactif des Flux d'Air & Ventilation</h2>", unsafe_allow_html=True)
    ventilation = data.get("Ventilation", {"v1": 0, "v2": 0, "v3": 0, "v4": 0, "ext": 0})
    cv1, cv2, cv3, cv4 = st.columns(4)
    changement_ventilation = False

    with cv1:
        v1_new = st.slider("Ventilateur 1", 0, 100, int(ventilation.get("v1", 0)), 10, key="slider_v1")
        if v1_new != ventilation.get("v1"):
            data["Ventilation"]["v1"] = v1_new
            changement_ventilation = True
    with cv2:
        v2_new = st.slider("Ventilateur 2", 0, 100, int(ventilation.get("v2", 0)), 10, key="slider_v2")
        if v2_new != ventilation.get("v2"):
            data["Ventilation"]["v2"] = v2_new
            changement_ventilation = True
    with cv3:
        v3_new = st.slider("Ventilateur 3", 0, 100, int(ventilation.get("v3", 0)), 10, key="slider_v3")
        if v3_new != ventilation.get("v3"):
            data["Ventilation"]["v3"] = v3_new
            changement_ventilation = True
    with cv4:
        v4_new = st.slider("Ventilateur 4", 0, 100, int(ventilation.get("v4", 0)), 10, key="slider_v4")
        if v4_new != ventilation.get("v4"):
            data["Ventilation"]["v4"] = v4_new
            changement_ventilation = True

    st.markdown("---")
    st.markdown("<h2 style='color: #cccccc; font-size: 18px;'>💨 Extracteur & Déshumidificateur</h2>", unsafe_allow_html=True)

    col_ext, col_dehum = st.columns(2)

    with col_ext:
        ext_mode = ventilation.get("ext_mode", "manuel")
        if ext_mode not in ("auto", "manuel"):
            ext_mode = "manuel"
        ext_mode_new = st.radio("Extracteur", ["auto", "manuel"], index=0 if ext_mode == "auto" else 1, horizontal=True, key="mode_ext")
        if ext_mode_new != ext_mode:
            data["Ventilation"]["ext_mode"] = ext_mode_new
            if save_current_data(data):
                st.success("Mode extracteur enregistré")
                time.sleep(0.2)
                st.rerun()
        ext_new = st.slider("Extracteur Air", 0, 100, int(ventilation.get("ext", 0)), 10, key="slider_ext", disabled=(ext_mode_new == "auto"))
        if ext_mode_new != "auto" and ext_new != ventilation.get("ext"):
            data["Ventilation"]["ext"] = ext_new
            changement_ventilation = True

    if changement_ventilation:
        if save_current_data(data):
            st.success("⚙️ Paramètres envoyés à l'ESP32 !")
            time.sleep(0.2)
            st.rerun()

    with col_dehum:
        dehum = data.get("Dehumidificateur", {"mode": "auto", "etat": 0})
        mode_actuel = dehum.get("mode", "auto")
        if mode_actuel not in ("auto", "on", "off"):
            mode_actuel = "auto"
        etat_txt = "ON" if int(dehum.get("etat", 0)) == 1 else "OFF"
        show_card("État relais", etat_txt, "#1abc9c" if etat_txt == "ON" else "#e74c3c")
        mode_new = st.radio("Mode déshumidificateur", ["auto", "on", "off"], index=["auto", "on", "off"].index(mode_actuel), horizontal=True, key="mode_dehum")
        if mode_new != mode_actuel:
            data.setdefault("Dehumidificateur", {})
            data["Dehumidificateur"]["mode"] = mode_new
            data["Dehumidificateur"]["etat"] = int(dehum.get("etat", 0))
            if save_current_data(data):
                st.success("Mode enregistré")
                time.sleep(0.2)
                st.rerun()

    st.markdown("---")
    st.markdown("<h2 style='color: #cccccc; font-size: 18px;'>🌿 Sols</h2>", unsafe_allow_html=True)
    plantes = data.get("Plantes", {})
    noms = load_noms()
    for index in range(1, NB_ZONES + 1):
        cle_zone = f"Zone_{index}"
        infos = plantes.get(cle_zone, plantes.get(f"Plante_{index}", {}))
        h_sol = infos.get("humidite_sol", None)
        valeur = "—" if h_sol is None else f"{h_sol} %"
        nom_defaut = noms.get(cle_zone, f"Zone {index}")
        c_nom, c_val = st.columns([3, 1])
        with c_nom:
            nom_new = st.text_input(" ", value=nom_defaut, key=f"nom_{cle_zone}", label_visibility="collapsed")
        with c_val:
            st.markdown(
                f"<div style='background:#1a1a1a;border-radius:8px;padding:8px 12px;border-left:4px solid #d4ac0d;text-align:right;font-size:20px;font-weight:bold;color:#d4ac0d;'>{valeur}</div>",
                unsafe_allow_html=True,
            )
        if nom_new != nom_defaut:
            noms[cle_zone] = nom_new.strip() or f"Zone {index}"
            save_noms(noms)
            st.rerun()

    st.markdown("---")
    st.subheader("📊 Graphiques des tendances temporelles (Données réelles du HDD)")
    col_g1, col_g2 = st.columns(2)
    with col_g1:
        st.write("Atmosphere (Temp / Hum Air / VPD)")
        if not df_history_env.empty:
            st.line_chart(df_history_env.tail(100))
        else:
            st.info("Accumulation des données climatiques...")
    with col_g2:
        st.write("Suivi Évolution des Sols (%)")
        if not df_history_plantes.empty:
            st.line_chart(df_history_plantes.tail(100))
        else:
            st.info("Accumulation des données de sol...")
else:
    st.error("En attente de données structurées dans data.json...")

time.sleep(20)
st.rerun()
