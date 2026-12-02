#!/usr/bin/env python3
import serial
import json
import time
import os

# --- CONFIGURATION PORT SÉRIE ---
SERIAL_PORT = '/dev/ttyTHS1'
BAUD_RATE = 115200

# --- CHEMINS DES FICHIERS ---
DATA_TEMPS_REEL = "data.json"
HDD_HISTORIQUE = "/media/janus_data/janus_history.jsonl"

INTERVALLE_LOG_SECONDS = 300  # 5 minutes
derniere_sauvegarde_hdd = 0
dernier_mtime_data = 0

def load_existing_data():
    default_structure = {
        "Environnement": {
            "temperature": 0.0, "humidite_air": 0.0, "pression": 0.0, "vpd": 0.0, "derniere_maj": "Aucune"
        },
        "Plantes": {},
        "Ventilation": {
            "v1": 0, "v2": 0, "v3": 0, "ext": 0, "ext_mode": "manuel", "derniere_maj": "Aucune"
        }
    }
    if os.path.exists(DATA_TEMPS_REEL):
        try:
            with open(DATA_TEMPS_REEL, "r") as f:
                data = json.load(f)
                if "Ventilation" not in data:
                    data["Ventilation"] = default_structure["Ventilation"]
                if "Plantes" not in data:
                    data["Plantes"] = {}
                return data
        except:
            return default_structure
    return default_structure

def envoyer_ordre_ventilation(ser, ventilation_dict):
    trame = {
        "v1": int(ventilation_dict.get("v1", 0)),
        "v2": int(ventilation_dict.get("v2", 0)),
        "v3": int(ventilation_dict.get("v3", 0)),
        "ext": int(ventilation_dict.get("ext", 0))
    }
    try:
        payload = json.dumps(trame) + "\n"
        ser.write(payload.encode('utf-8'))
        ser.flush()
        print(f"➔ [SERIE EXPORT] Ordre envoyé à l'ESP32 : {payload.strip()}")
    except Exception as e:
        print(f"[ERREUR ENVOI SERIE] : {e}")

def est_paquet_zone_sol(data_recu):
    try:
        press_val = float(data_recu.get("press", 0.0))
    except (TypeError, ValueError):
        return False
    return 1.0 <= press_val <= 20.0

def main():
    global derniere_sauvegarde_hdd, dernier_mtime_data
    print("=========================================")
    print("JETSON ORIN - Gestion Interactive Fan Control")
    print("=========================================")

    system_data = load_existing_data()

    if os.path.exists(DATA_TEMPS_REEL):
        dernier_mtime_data = os.path.getmtime(DATA_TEMPS_REEL)

    try:
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1)
        ser.flushInput()
        ser.flushOutput()

        while True:
            timestamp_actuel = time.strftime("%Y-%m-%d %H:%M:%S")

            if os.path.exists(DATA_TEMPS_REEL):
                current_mtime = os.path.getmtime(DATA_TEMPS_REEL)
                if current_mtime > dernier_mtime_data:
                    time.sleep(0.05)
                    try:
                        with open(DATA_TEMPS_REEL, "r") as f:
                            updated_data = json.load(f)

                            if "Ventilation" in updated_data:
                                v_old = system_data["Ventilation"]
                                v_new = updated_data["Ventilation"]
                                system_data["Ventilation"]["ext_mode"] = v_new.get("ext_mode", "manuel")

                                change_detecte = (
                                    int(v_new.get("v1", 0)) != int(v_old.get("v1", 0)) or
                                    int(v_new.get("v2", 0)) != int(v_old.get("v2", 0)) or
                                    int(v_new.get("v3", 0)) != int(v_old.get("v3", 0)) or
                                    int(v_new.get("ext", 0)) != int(v_old.get("ext", 0))
                                )

                                if change_detecte:
                                    for key in ["v1", "v2", "v3", "ext"]:
                                        system_data["Ventilation"][key] = int(v_new.get(key, 0))
                                    system_data["Ventilation"]["derniere_maj"] = timestamp_actuel
                                    envoyer_ordre_ventilation(ser, system_data["Ventilation"])

                                dehum_new = updated_data.get("Dehumidificateur", {}).get("mode")
                                dehum_old = system_data.get("Dehumidificateur", {}).get("mode")
                                if dehum_new and dehum_new != dehum_old:
                                    system_data.setdefault("Dehumidificateur", {})["mode"] = dehum_new
                                    cmd = json.dumps({"dehum": dehum_new}) + "\n"
                                    ser.write(cmd.encode())
                                    ser.flush()
                                    print(f"[DEHUM] Mode envoyé : {dehum_new}")

                        dernier_mtime_data = current_mtime
                    except Exception as e:
                        print(f"[ERREUR LECTURE CHANGEMENT] : {e}")

            if ser.in_waiting > 0:
                line = ser.readline().decode('utf-8', errors='ignore').strip()

                if line.startswith('{') and line.endswith('}'):
                    try:
                        data_recu = json.loads(line)
                        fichier_modifie = False

                        if est_paquet_zone_sol(data_recu):
                            node_idx = int(float(data_recu.get("press", 1)))
                            node_id = f"Zone_{node_idx}"
                            system_data["Plantes"][node_id] = {
                                "humidite_sol": data_recu.get("soil", 0.0),
                                "derniere_maj": timestamp_actuel
                            }
                            print(f"[CAPTEUR SOL] {node_id} mis à jour : {data_recu.get('soil', 0.0)}%")
                            fichier_modifie = True

                        elif "temp" in data_recu:
                            system_data["Environnement"] = {
                                "temperature": data_recu.get("temp", 0.0),
                                "humidite_air": data_recu.get("hum", 0.0),
                                "pression": data_recu.get("press", 0.0),
                                "vpd": data_recu.get("vpd", 0.0),
                                "derniere_maj": timestamp_actuel
                            }
                            print(f"[SHT] Climat mis à jour | Temp: {system_data['Environnement']['temperature']}°C")
                            if system_data["Ventilation"].get("ext_mode") == "auto":
                                temp = system_data["Environnement"]["temperature"]
                                current = system_data["Ventilation"]["ext"]
                                if temp >= 27.5:
                                    new_ext = 100
                                elif temp >= 24.0:
                                    new_ext = 70
                                elif temp < 22.0:
                                    new_ext = 30
                                else:
                                    new_ext = current
                                if new_ext != current:
                                    system_data["Ventilation"]["ext"] = new_ext
                                    envoyer_ordre_ventilation(ser, system_data["Ventilation"])
                                    print(f"[AUTO] Extracteur -> {new_ext}% (temp {temp}°C)")
                            fichier_modifie = True

                        if "dehum_etat" in data_recu or "dehum_mode" in data_recu:
                            system_data.setdefault("Dehumidificateur", {})
                            if "dehum_etat" in data_recu:
                                system_data["Dehumidificateur"]["etat"] = int(data_recu.get("dehum_etat", 0))
                            if "dehum_mode" in data_recu:
                                m = int(data_recu.get("dehum_mode", 0))
                                system_data["Dehumidificateur"]["mode"] = "on" if m == 1 else "off" if m == 2 else "auto"
                            print("[DEHUM RETOUR] mode=" + str(system_data["Dehumidificateur"].get("mode")))
                            fichier_modifie = True

                        if "v1" in data_recu or "ext" in data_recu:
                            system_data["Ventilation"] = {
                                "v1": int(data_recu.get("v1", system_data["Ventilation"]["v1"])),
                                "v2": int(data_recu.get("v2", system_data["Ventilation"]["v2"])),
                                "v3": int(data_recu.get("v3", system_data["Ventilation"]["v3"])),
                                "ext": int(data_recu.get("ext", system_data["Ventilation"]["ext"])),
                                "derniere_maj": timestamp_actuel
                            }
                            print(f"[RETOUR ESP32] Etat actuel appliqué")
                            fichier_modifie = True

                        if fichier_modifie:
                            with open(DATA_TEMPS_REEL, "w") as f:
                                json.dump(system_data, f, indent=4)
                            dernier_mtime_data = os.path.getmtime(DATA_TEMPS_REEL)

                    except json.JSONDecodeError:
                        pass

            temps_actuel = time.time()
            if temps_actuel - derniere_sauvegarde_hdd >= INTERVALLE_LOG_SECONDS:
                snapshot = {
                    "timestamp": timestamp_actuel,
                    "data": system_data
                }
                os.makedirs(os.path.dirname(HDD_HISTORIQUE), exist_ok=True)
                try:
                    with open(HDD_HISTORIQUE, "a") as f_hdd:
                        f_hdd.write(json.dumps(snapshot) + "\n")
                    print(f"➔ [HDD] Snapshot historique enregistré")
                    derniere_sauvegarde_hdd = temps_actuel
                except Exception as e:
                    print(f"[ERREUR ARCHIVAGE HDD] : {e}")

            time.sleep(0.05)

    except KeyboardInterrupt:
        print("\n[SYSTÈME] Arrêt manuel propre.")
    except Exception as e:
        print(f"Erreur série globale : {e}")

if __name__ == "__main__":
    main()
