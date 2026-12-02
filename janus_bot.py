import telebot
import json
import os
import time

# ——— À CONFIGURER ———
BOT_TOKEN = "TON_TOKEN_ICI"
ADMIN_ID = 123456789          # ton ID Telegram

bot = telebot.TeleBot(BOT_TOKEN)
DATA_FILE = "data.json"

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
    except:
        return False

def is_authorized(message):
    return message.from_user.id == ADMIN_ID

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    if not is_authorized(message):
        return
    text = (
        "🌿 **Système Janus Orion Connecté** 🌿\n\n"
        "Commandes disponibles :\n"
        "📊 /status - Voir le climat et l'état des sols en direct\n"
        "💨 /ventilation - Voir la vitesse des flux d'air (PWM)\n"
        "⚙️ Ex: `/set v1 50` - Changer la vitesse (v1, v2, v3, ext) de 0 à 100%"
    )
    bot.reply_to(message, text, parse_mode="Markdown")

@bot.message_handler(commands=['status'])
def send_status(message):
    if not is_authorized(message):
        return
    
    data = get_current_data()
    if not data:
        bot.reply_to(message, "⚠️ Erreur : Impossible de lire les données temps réel (data.json).")
        return
        
    env = data.get("Environnement", {})
    plantes = data.get("Plantes", {})
    
    msg = "🌍 **CLIMAT BOX**\n"
    msg += f"🌡️ Température : {env.get('temperature', 0.0)} °C\n"
    msg += f"💧 Humidité Air : {env.get('humidite_air', 0.0)} %\n"
    msg += f"📉 VPD : {env.get('vpd', 0.0)} kPa\n\n"
    
    msg += "🌿 **HUMIDITÉ DES SOLS**\n"
    for nom_plante, infos in plantes.items():
        nom_propre = nom_plante.replace("_", " ")
        msg += f"🔹 {nom_propre} : {infos.get('humidite_sol', 0.0)} %\n"
        
    bot.reply_to(message, msg, parse_mode="Markdown")

@bot.message_handler(commands=['ventilation'])
def send_ventilation(message):
    if not is_authorized(message):
        return
        
    data = get_current_data()
    if not data:
        bot.reply_to(message, "⚠️ Erreur : Impossible de lire data.json.")
        return
        
    ventilation = data.get("Ventilation", {})
    if not ventilation:
        bot.reply_to(message, "💨 Aucune donnée de ventilation active pour le moment.")
        return
        
    msg = "💨 **FLUX D'AIR & PWM**\n"
    for nom_equipement, vitesse in ventilation.items():
        nom_propre = nom_equipement.replace("_", " ").title()
        
        try:
            vitesse_num = int(vitesse)
        except (ValueError, TypeError):
            vitesse_num = 0
            
        statut = "🟢" if vitesse_num > 0 else "🔴"
        msg += f"{statut} {nom_propre} : {vitesse} %\n"
        
    bot.reply_to(message, msg, parse_mode="Markdown")

@bot.message_handler(commands=['set'])
def set_ventilation_text(message):
    if not is_authorized(message):
        return
        
    args = message.text.split()
    if len(args) < 3:
        bot.reply_to(message, "⚠️ Format incorrect. Utilisez : `/set [appareil] [valeur]`\nExemple : `/set v1 50` ou `/set ext 80`", parse_mode="Markdown")
        return
        
    device = args[1].lower()
    try:
        valeur = int(args[2])
    except ValueError:
        bot.reply_to(message, "⚠️ La valeur doit être un nombre entier entre 0 et 100.")
        return

    if device not in ["v1", "v2", "v3", "ext"]:
        bot.reply_to(message, "⚠️ Appareil inconnu. Choisissez parmi : v1, v2, v3, ext")
        return
        
    if valeur < 0 or valeur > 100:
        bot.reply_to(message, "⚠️ La puissance doit être comprise entre 0% et 100%.")
        return
        
    data = get_current_data()
    if not data:
        bot.reply_to(message, "⚠️ Erreur : Impossible de lire data.json.")
        return
        
    if "Ventilation" not in data:
        data["Ventilation"] = {}
        
    data["Ventilation"][device] = valeur
    
    if save_current_data(data):
        bot.reply_to(message, f"✅ Modification enregistrée : **{device.upper()}** réglé sur **{valeur}%** !", parse_mode="Markdown")
    else:
        bot.reply_to(message, "⚠️ Erreur lors de l'écriture dans data.json.")

if __name__ == "__main__":
    print("🤖 Le Bot Janus Orion est en cours d'exécution...")
    while True:
        try:
            bot.polling(non_stop=True, timeout=60, long_polling_timeout=60)
        except Exception as e:
            print(f"📡 Pause réseau détectée, reconnexion dans 20 secondes... (Erreur : {e})")
            time.sleep(20)
