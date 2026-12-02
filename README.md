# Culture Indoor — ESP32 + Jetson

Système d’automatisation local pour culture indoor.  
Réseau isolé, dashboard Streamlit, bot Telegram et cycle 12/12 autonome.

## Architecture

- **Jetson** : cerveau central  
  - `janus_receiver.py` : communication série avec l’ESP32 principal + gestion de `data.json`  
  - `janus_dashboard.py` : interface web Streamlit (contrôles + graphiques)  
  - `janus_bot.py` : bot Telegram pour le suivi et les commandes à distance  
  - Services système qui relancent automatiquement les processus après un plantage ou une coupure

- **ESP32 Gateway** : reçoit les ordres de ventilation et les redistribue en ESP-NOW aux ventilateurs et à l’extracteur

- **ESP32 Prises** :  
  - Prise A : déshumidificateur (auto selon humidité ou forcé)  
  - Prise B : lampes en cycle 12/12 autonome (DS3231, minuit → midi)

- **Capteurs** : SHTxx (climat haute précision) + capteurs d’humidité de sol par zone

## Fonctionnement

Les ESP32 envoient les mesures → le receiver les écrit dans `data.json` → le dashboard et le bot les affichent.  
Toute modification (dashboard ou Telegram) est renvoyée aux ESP32.  
Le cycle des lampes continue même si la Jetson ou le réseau tombe.

## Avertissement

Le projet manipule du 230 V. Sécurité obligatoire (section de câble, terre non coupée, séparation basse/haute tension).
