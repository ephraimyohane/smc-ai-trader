
import os
import logging
import requests
import asyncio
from google import genai
from google.genai import types
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

MARCHES = ["EURUSD", "GBPUSD"]

API_KEY = os.getenv("TWELVE_DATA_API_KEY")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

client_gemini = (
    genai.Client(api_key=GEMINI_API_KEY)
    if GEMINI_API_KEY
    else None
)


def recuperer_bougies_forex(symbole="EUR/USD", intervalle="15min"): 

    url = "https://api.twelvedata.com/time_series"

    parametres = {
        
        "symbol": symbole,
        "interval": intervalle,
        "outputsize": 100,
        "apikey": API_KEY,
        "timezone": "UTC"
    }

    try:
        reponse = requests.get(
            url,
            params=parametres,
            timeout=20
        )
        reponse.raise_for_status()
        donnees = reponse.json()

    except requests.RequestException as erreur:
        return None, f"Erreur de connexion : {erreur}"

    except ValueError:
        return None, "Réponse API invalide."

    if "values" not in donnees:
        return None, donnees.get("message", "Erreur API")

    maintenant = datetime.now(ZoneInfo("UTC"))
    bougies = []

    for ligne in reversed(donnees["values"]):

        debut_utc = datetime.strptime(
            ligne["datetime"],
            "%Y-%m-%d %H:%M:%S"
        ).replace(tzinfo=ZoneInfo("UTC"))

        duree = 60 if intervalle == "1h" else 15
        fin_utc = debut_utc + timedelta(minutes=duree)

        # Ignorer les bougies non clôturées
        if fin_utc > maintenant:
            continue

        heure_locale = debut_utc.astimezone(
            ZoneInfo("Africa/Lubumbashi")
        )

        bougies.append({
            "datetime": heure_locale,
            "open": float(ligne["open"]),
            "high": float(ligne["high"]),
            "low": float(ligne["low"]),
            "close": float(ligne["close"])
        })

    if not bougies:
        return None, "Aucune bougie clôturée disponible."

    return bougies, None
async def testforex(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "⏳ Récupération des bougies EUR/USD en M15..."
    )

    bougies, erreur = recuperer_bougies_forex("EUR/USD")

    if erreur:
        await update.message.reply_text(f"❌ Erreur Twelve Data : {erreur}")
        return

    if not bougies:
        await update.message.reply_text("❌ Aucune bougie reçue.")
        return

    dernieres = bougies[-15:]

    lignes = [
        "📊 TEST FOREX — EUR/USD",
        f"{len(bougies)} bougies clôturées récupérées en M15.",
        "Voici les 15 dernières :",
        ""
    ]

    for bougie in dernieres:
        lignes.append(
            f"{bougie['datetime']}\n"
            f"O: {bougie['open']:.5f} | H: {bougie['high']:.5f}\n"
            f"L: {bougie['low']:.5f} | C: {bougie['close']:.5f}\n"
        )

    await update.message.reply_text("\n".join(lignes))
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔥 BIENVENUE SUR SMC AI TRADER !\n\n"
        "Ton assistant spécialisé en Smart Money Concepts.\n\n"
        "📊 Timeframe principal : M15\n"
        "📈 Marchés : EURUSD, FLIPX1, FX V20\n\n"
        "Tape /aide pour découvrir mes fonctions."
    ) 
    
async def details(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rapport = context.user_data.get("dernier_rapport")

    if not rapport:
        await update.message.reply_text(
            "Aucun rapport disponible. Lance d'abord /analyse."
        )
        return

    for i in range(0, len(rapport), 4000):
        await update.message.reply_text(
            rapport[i:i + 4000]
            )
async def analyse(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "⏳ Analyse SMC en cours...\n"
        "Récupération des données M15."
    )

        # Récupération M15 EUR/USD
    bougies_m15, erreur_m15 = recuperer_bougies_forex(
        "EUR/USD",
        intervalle="15min"
    )
    await update.message.reply_text("✅ Récupération EUR/USD terminée.")

    # Récupération GBP/USD M15
    bougies_gbp_m15, erreur_gbp_m15 = recuperer_bougies_forex(
        "GBP/USD",
        intervalle="15min"
    )

    # Vérification des erreurs EUR/USD
    if erreur_m15:
        await update.message.reply_text(
            f"❌ Erreur EUR/USD : {erreur_m15}"
        )
        return

    # Vérification des erreurs GBP/USD
    if erreur_gbp_m15:
        await update.message.reply_text(
            f"❌ Erreur GBP/USD : {erreur_gbp_m15}"
        )
        return

    await update.message.reply_text(
        f"✅ GBP/USD M15 : {len(bougies_gbp_m15)} bougies récupérées."
        )  

    # Vérification des données
    if not bougies_m15 or len(bougies_m15) < 20:
        await update.message.reply_text(
            "❌ Données M15 insuffisantes."
        )
        return

                # Analyse SMC M15
    rapport_complet = analyser_smc(bougies_m15)
    context.user_data["dernier_rapport"] = rapport_complet
    resultat = rapport_complet

    await update.message.reply_text(
        "✅ Analyse SMC M15 terminée."
    )

    lignes = rapport_complet.splitlines()

    def extraire(mot, defaut="Information indisponible"):
        return next(
            (ligne for ligne in lignes if mot in ligne),
            defaut
        )

    await update.message.reply_text(rapport_complet)
async def actifs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    liste = "\n".join(
        f"{i}. {marche}"
        for i, marche in enumerate(MARCHES, start=1)
    )

    await update.message.reply_text(
        "📈 MARCHÉS DISPONIBLES\n\n"
        f"{liste}\n\n"
        "Timeframe principal : M15."
    )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 SMC AI TRADER\n"
        "Serveur : actif ✅\n"
        "Telegram : connecté ✅\n"
        "Moteur SMC : en construction ⚙️\n"
        "Données de marché : non connectées."
    )

async def aide(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📚 COMMANDES\n\n"
        "/start - Accueil\n"
        "/analyse - Demander une analyse\n"
        "/actifs - Voir les marchés\n"
        "/status - État du système\n"
        "/aide - Guide\n\n"
        "Tu peux aussi me poser des questions sur le SMC."
    )

REPONSES = {
    "bos": (
        "📈 BOS = Break of Structure.\n\n"
        "C'est une cassure de structure qui indique "
        "une possible continuation de tendance.\n"
        "On attend une cassure confirmée, idéalement "
        "par la clôture d'une bougie."
    ),
    "choch": (
        "🔄 CHoCH = Change of Character.\n\n"
        "C'est un premier signe possible de changement "
        "de direction du marché.\n"
        "Il doit être confirmé par le contexte."
    ),
    "fvg": (
        "⚡ FVG = Fair Value Gap.\n\n"
        "C'est une inefficacité de prix visible entre "
        "trois bougies, lorsque la première et la troisième "
        "ne se chevauchent pas dans leur zone de mèches."
    ),
    "order block": (
        "🧱 ORDER BLOCK.\n\n"
        "C'est une zone associée à la dernière bougie "
        "opposée avant un déplacement impulsif du prix. "
        "Toutes les zones ne sont pas des Order Blocks valides."
    ),
    "liquidité": (
        "💧 LIQUIDITÉ.\n\n"
        "Elle se trouve souvent autour des anciens sommets, "
        "des anciens creux et des niveaux égaux. "
        "Le prix peut venir balayer ces niveaux avant "
        "un mouvement dans l'autre direction."
    ),
    "liquidite": (
        "💧 LIQUIDITÉ.\n\n"
        "Elle se trouve souvent autour des anciens sommets, "
        "des anciens creux et des niveaux égaux. "
        "Le prix peut venir balayer ces niveaux avant "
        "un mouvement dans l'autre direction."
    ),
    "smc": (
        "📚 SMC = Smart Money Concepts.\n\n"
        "Une approche d'analyse du marché qui étudie "
        "notamment la structure, la liquidité, les "
        "Order Blocks et les FVG."
    ),
}


async def repondre(update: Update, context: ContextTypes.DEFAULT_TYPE):

    question = update.message.text.lower().strip()

    # 1. Conversation et politesse
    reponse = repondre_conversation(question)

    if reponse:
        await update.message.reply_text(reponse)
        return

    # 2. Réponses prédéfinies sur le SMC
    for mot, reponse in REPONSES.items():
        if mot in question:
            await update.message.reply_text(reponse)
            return

    # 3. Réponse par défaut
    await update.message.reply_text(
        "🤖 J'ai bien reçu votre message !\n\n"
        "Je suis SMC AI TRADER, votre assistant "
        "spécialisé en Smart Money Concepts.\n\n"
        "Je peux vous aider avec :\n"
        "📊 BOS et CHoCH\n"
        "💧 Liquidité et IDM\n"
        "📦 Order Blocks\n"
        "🟢 FVG\n"
        "📈 Premium et Discount\n\n"
        "Essayez /aide pour découvrir mes commandes."
    )   


def detecter_idm(bougies, direction_bos, niveau_idm, indice_bos=None):

    resultat = {
        "niveau": niveau_idm,
        "direction": direction_bos,
        "balayage": False,
        "meche": None,
        "confirmation": False,
        "message": "En attente d'un IDM valide."
    }

    if (
        len(bougies) < 2
        or niveau_idm is None
        or indice_bos is None
        or indice_bos < 0
        or indice_bos >= len(bougies)
    ):
        return resultat

    precedente = bougies[-2]
    derniere = bougies[-1]

    if direction_bos == "HAUSSIER":

        balayage_actuel = (
            len(bougies) - 1 > indice_bos
            and derniere["low"] < niveau_idm
            and derniere["close"] > niveau_idm
        )

        balayage_precedent = (
            len(bougies) - 2 > indice_bos
            and precedente["low"] < niveau_idm
            and precedente["close"] > niveau_idm
        )

        englobante = (
            precedente["close"] < precedente["open"]
            and derniere["close"] > derniere["open"]
            and derniere["open"] <= precedente["close"]
            and derniere["close"] >= precedente["open"]
        )

    elif direction_bos == "BAISSIER":

        balayage_actuel = (
            len(bougies) - 1 > indice_bos
            and derniere["high"] > niveau_idm
            and derniere["close"] < niveau_idm
        )

        balayage_precedent = (
            len(bougies) - 2 > indice_bos
            and precedente["high"] > niveau_idm
            and precedente["close"] < niveau_idm
        )

        englobante = (
            precedente["close"] > precedente["open"]
            and derniere["close"] < derniere["open"]
            and derniere["open"] >= precedente["close"]
            and derniere["close"] <= precedente["open"]
        )

    else:
        return resultat

    if balayage_actuel:
        resultat["balayage"] = True
        resultat["meche"] = (
            derniere["low"]
            if direction_bos == "HAUSSIER"
            else derniere["high"]
        )
        resultat["message"] = "Balayage IDM confirmé — entrée directe à évaluer."

    elif balayage_precedent and englobante:
        resultat["balayage"] = True
        resultat["confirmation"] = True
        resultat["meche"] = (
            precedente["low"]
            if direction_bos == "HAUSSIER"
            else precedente["high"]
        )
        resultat["message"] = "Balayage IDM suivi d'un englobement confirmé."

    else:
        resultat["message"] = "En attente du balayage ou de sa confirmation."

    return resultat
    
def detecter_choch(bougies):
    if len(bougies) < 12:
        return "Données insuffisantes pour analyser le CHoCH."

    sommets = []
    creux = []

    for i in range(2, len(bougies) - 2):
        bougie = bougies[i]

        if all(
            bougie["high"] > bougies[j]["high"]
            for j in range(i - 2, i + 3) if j != i
        ):
            sommets.append((i, bougie["high"]))

        if all(
            bougie["low"] < bougies[j]["low"]
            for j in range(i - 2, i + 3) if j != i
        ):
            creux.append((i, bougie["low"]))

    if len(sommets) < 2 or len(creux) < 2:
        return "Structure insuffisante pour confirmer un CHoCH."

    dernier_high = sommets[-1][1]
    dernier_low = creux[-1][1]

    ancien_high = sommets[-2][1]
    ancien_low = creux[-2][1]

    tendance = "NEUTRE"

    if dernier_high > ancien_high and dernier_low > ancien_low:
        tendance = "HAUSSIERE"

    elif dernier_high < ancien_high and dernier_low < ancien_low:
        tendance = "BAISSIERE"

    derniere = bougies[-1]
    precedente = bougies[-2]

    if (
        tendance == "HAUSSIERE"
        and derniere["close"] < dernier_low
        and precedente["close"] >= dernier_low
    ):
        return "🔴 CHoCH BAISSIER potentiel : cassure récente du dernier creux."

    if (
        tendance == "BAISSIERE"
        and derniere["close"] > dernier_high
        and precedente["close"] <= dernier_high
    ):
        return "🟢 CHoCH HAUSSIER potentiel : cassure récente du dernier sommet."

    return f"Aucun CHoCH détecté. Tendance : {tendance}."                


def analyser_smc(bougies):
    """
    Analyse SMC sur les bougies M15.
    """

    if len(bougies) < 7:
        return "Il faut au moins 7 bougies pour commencer l'analyse."

    resultats = []

    # 1. DETECTION DU CHOCH
    resultat_choch = detecter_choch(bougies)
    resultats.append(resultat_choch)

    # 2. IDENTIFICATION DES SWINGS
    sommets = []
    creux = []

    for i in range(2, len(bougies) - 2):
        bougie = bougies[i]

        if all(
            bougie["high"] > bougies[j]["high"]
            for j in range(i - 2, i + 3) if j != i
        ):
            sommets.append(bougie["high"])

        if all(
            bougie["low"] < bougies[j]["low"]
            for j in range(i - 2, i + 3) if j != i
        ):
            creux.append(bougie["low"])

    if len(sommets) >= 2 and len(creux) >= 2:
        resultats.append(
            f"🔎 Deux derniers sommets : {sommets[-2]} → {sommets[-1]}"
        )
        resultats.append(
            f"🔎 Deux derniers creux : {creux[-2]} → {creux[-1]}"
        ) 
        

    # PREPARATION DE LA DETECTION DU RANGE
    range_confirme = False
    borne_haute = None
    borne_basse = None

    # Mémoire historique du BOS de range
    bos_range_trouve = False
    direction_bos_range = None
    niveau_bos_range = None
    indice_bos_range = None
    idm_initial_range = None

    def compter_contacts(indices):
        contacts = 0
        dernier_contact = -3

        for indice in indices:
            if indice - dernier_contact >= 2:
                contacts += 1
                dernier_contact = indice

        return contacts

    # 1. Détecter un range actuellement actif
    fenetre_range = bougies[-20:]

    if len(fenetre_range) >= 10:
        borne_haute = max(b["high"] for b in fenetre_range)
        borne_basse = min(b["low"] for b in fenetre_range)

        amplitude = borne_haute - borne_basse
        tolerance = amplitude * 0.12

        touches_hautes = [
            i for i, b in enumerate(fenetre_range)
            if b["high"] >= borne_haute - tolerance
        ]

        touches_basses = [
            i for i, b in enumerate(fenetre_range)
            if b["low"] <= borne_basse + tolerance
        ]

        if (
            compter_contacts(touches_hautes) >= 2
            and compter_contacts(touches_basses) >= 2
        ):
            range_confirme = True

    # 2. Retrouver la dernière cassure historique d'un range
    for i in range(len(bougies) - 1, 19, -1):

        fenetre = bougies[i - 20:i]

        haut = max(b["high"] for b in fenetre)
        bas = min(b["low"] for b in fenetre)

        amplitude = haut - bas
        tolerance = amplitude * 0.12

        contacts_hauts = [
            j for j, b in enumerate(fenetre)
            if b["high"] >= haut - tolerance
        ]

        contacts_bas = [
            j for j, b in enumerate(fenetre)
            if b["low"] <= bas + tolerance
        ]

        range_valide = (
            compter_contacts(contacts_hauts) >= 2
            and compter_contacts(contacts_bas) >= 2
        )

        if not range_valide:
            continue

        precedente = bougies[i - 1]
        actuelle = bougies[i]

        if (
            precedente["close"] <= haut
            and actuelle["close"] > haut
        ):
            bos_range_trouve = True
            direction_bos_range = "HAUSSIER"
            niveau_bos_range = haut
            indice_bos_range = i
            break

        elif (
            precedente["close"] >= bas
            and actuelle["close"] < bas
        ):
            bos_range_trouve = True
            direction_bos_range = "BAISSIER"
            niveau_bos_range = bas
            indice_bos_range = i
            break
                                                  
 
        # 3. DETECTION DU BOS ET IDM DYNAMIQUE
    direction_bos = None
    niveau_bos = None
    niveau_idm = None
    indice_bos = None

    if bos_range_trouve:

        direction_bos = direction_bos_range
        niveau_bos = niveau_bos_range 
        indice_bos = indice_bos_range

        # Chercher le dernier swing confirmé après le BOS
        if direction_bos == "HAUSSIER":

            for j in range(len(bougies) - 3, indice_bos_range + 1, -1):
                if all(
                    bougies[j]["low"] < bougies[k]["low"]
                    for k in range(j - 2, j + 3)
                    if k != j
                ):
                    niveau_idm = bougies[j]["low"]
                    break

            # Si aucun nouveau creux, chercher le dernier creux du range
            if niveau_idm is None:
                for j in range(indice_bos_range - 3, max(1, indice_bos_range - 22), -1):
                    if all(
                        bougies[j]["low"] < bougies[k]["low"]
                        for k in range(j - 2, j + 3)
                        if k != j
                    ):
                        niveau_idm = bougies[j]["low"]
                        break

        elif direction_bos == "BAISSIER":

            for j in range(len(bougies) - 3, indice_bos_range + 1, -1):
                if all(
                    bougies[j]["high"] > bougies[k]["high"]
                    for k in range(j - 2, j + 3)
                    if k != j
                ):
                    niveau_idm = bougies[j]["high"]
                    break

            # Si aucun nouveau sommet, chercher le dernier sommet du range
            if niveau_idm is None:
                for j in range(indice_bos_range - 3, max(1, indice_bos_range - 22), -1):
                    if all(
                        bougies[j]["high"] > bougies[k]["high"]
                        for k in range(j - 2, j + 3)
                        if k != j
                    ):
                        niveau_idm = bougies[j]["high"]
                        break

    else:

        # BOS classique hors range
        debut = max(1, len(bougies) - 5)

        for i in range(debut, len(bougies)):
            precedente = bougies[i - 1]
            actuelle = bougies[i]

            sommets_connus = []
            creux_connus = []

            for j in range(2, i - 2):
                if all(
                    bougies[j]["high"] > bougies[k]["high"]
                    for k in range(j - 2, j + 3)
                    if k != j
                ):
                    sommets_connus.append(bougies[j]["high"])

                if all(
                    bougies[j]["low"] < bougies[k]["low"]
                    for k in range(j - 2, j + 3)
                    if k != j
                ):
                    creux_connus.append(bougies[j]["low"])

            if sommets_connus:
                dernier_sommet = sommets_connus[-1]

                if (
                    precedente["close"] <= dernier_sommet
                    and actuelle["close"] > dernier_sommet
                ):
                    direction_bos = "HAUSSIER"
                    niveau_bos = dernier_sommet
                    indice_bos = i
                    niveau_idm = None

                    for j in range(i - 3, 1, -1):
                        if all(
                            bougies[j]["low"] < bougies[k]["low"]
                            for k in range(j - 2, j + 3)
                            if k != j
                        ):
                            niveau_idm = bougies[j]["low"]
                            break
            if creux_connus:
                dernier_creux = creux_connus[-1]

                if (
                    precedente["close"] >= dernier_creux
                    and actuelle["close"] < dernier_creux
                ):
                    direction_bos = "BAISSIER"
                    niveau_bos = dernier_creux
                    indice_bos = i
                    niveau_idm = None

                    for j in range(i - 3, 1, -1):
                        if all(
                            bougies[j]["high"] > bougies[k]["high"]
                            for k in range(j - 2, j + 3)
                            if k != j
                        ):
                            niveau_idm = bougies[j]["high"]
                            break
    if direction_bos == "HAUSSIER":
        resultats.append(f"🟢 BOS HAUSSIER confirmé : {niveau_bos:.5f}")

    elif direction_bos == "BAISSIER":
        resultats.append(f"🔴 BOS BAISSIER confirmé : {niveau_bos:.5f}")

    else:
        resultats.append("Aucun BOS confirmé récemment.")

    if niveau_idm is not None:
        resultats.append(f"📍 IDM dynamique : {niveau_idm:.5f}")
            
    # 4. DETECTION DU BALAYAGE IDM
    idm = detecter_idm(
    bougies,
    direction_bos,
    niveau_idm,
    indice_bos
    )

    resultats.append(idm["message"])

    if idm["confirmation"]:
        resultats.append("✅ CONFIRMATION D'ENTRÉE PAR ENGLOBEMENT")

    if idm["balayage"] and idm["meche"] is not None:
        resultats.append(
            f"📍 Mèche de balayage : {idm['meche']:.5f}"
        )

    if niveau_idm is not None:
        resultats.append(
            f"📍 Niveau IDM : {niveau_idm:.5f}"
        )

    # 5. CALCUL DE L'ATR
    periodes_atr = 14
    plages = []

    for i in range(1, len(bougies)):
        high = bougies[i]["high"]
        low = bougies[i]["low"]
        close_precedent = bougies[i - 1]["close"]

        plage = max(
            high - low,
            abs(high - close_precedent),
            abs(low - close_precedent)
        )

        plages.append(plage)

    atr = (
        sum(plages[-periodes_atr:]) / periodes_atr
        if len(plages) >= periodes_atr
        else 0
    )

    if atr == 0:
        resultats.append(
            "⚠️ ATR insuffisant : objectifs TP non fiables."
        )

    # 6. PREPARATION DES OBJECTIFS TP
    distance_min = atr * 0.5
    dernier_prix = bougies[-1]["close"]

    niveaux_tp_sell = sorted(
        set(
            niveau for niveau in creux
            if niveau < dernier_prix - distance_min
            and niveau != creux[-1]
        ),
        reverse=True
    ) if creux else []

    niveaux_tp_buy = sorted(
        set(
            niveau for niveau in sommets
            if niveau > dernier_prix + distance_min
            and niveau != sommets[-1]
        )
    ) if sommets else []

    distance_tp = atr * 0.5

    tp_sell = []
    for niveau in niveaux_tp_sell:
        if not tp_sell or abs(niveau - tp_sell[-1]) >= distance_tp:
            tp_sell.append(niveau)

        if len(tp_sell) == 3:
            break

    tp_buy = []
    for niveau in niveaux_tp_buy:
        if not tp_buy or abs(niveau - tp_buy[-1]) >= distance_tp:
            tp_buy.append(niveau)

        if len(tp_buy) == 3:
            break

    # 7. DETERMINATION DE LA STRUCTURE M15
    tendance = "NEUTRE"

    if len(sommets) >= 2 and len(creux) >= 2:
        if (
            sommets[-1] > sommets[-2]
            and creux[-1] > creux[-2]
        ):
            tendance = "HAUSSIERE"

        elif (
            sommets[-1] < sommets[-2]
            and creux[-1] < creux[-2]
        ):
            tendance = "BAISSIERE"
    
    # 8. CLASSIFICATION DU MARCHE

    situation_marche = "TRANSITION"

    cassure_range = (
        range_confirme
        and (
            bougies[-1]["close"] > borne_haute
            or bougies[-1]["close"] < borne_basse
        )
    )

    if range_confirme and not cassure_range:
        situation_marche = "CONSOLIDATION"

    elif cassure_range:
        if direction_bos == "HAUSSIER":
            if tendance == "BAISSIERE":
                situation_marche = "TRANSITION"
            else:
                situation_marche = "TENDANCE HAUSSIERE"

        elif direction_bos == "BAISSIER":
            if tendance == "HAUSSIERE":
                situation_marche = "TRANSITION"
            else:
                situation_marche = "TENDANCE BAISSIERE"

    elif tendance == "HAUSSIERE":
        situation_marche = "TENDANCE HAUSSIERE"

    elif tendance == "BAISSIERE":
        situation_marche = "TENDANCE BAISSIERE"

    resultats.append(f"📊 Tendance M15 : {tendance}")
    resultats.append(f"🌍 Situation du marché : {situation_marche}")

    if situation_marche == "CONSOLIDATION":
        resultats.append(f"🔺 Borne haute : {borne_haute:.5f}")
        resultats.append(f"🔻 Borne basse : {borne_basse:.5f}")
        resultats.append("⏳ Attendre une cassure confirmée.")

    elif situation_marche == "TRANSITION":
        resultats.append("⚠️ Attendre une nouvelle confirmation.")

    elif situation_marche == "TENDANCE HAUSSIERE":
        resultats.append("🟢 Rechercher prioritairement les BUY.")

    elif situation_marche == "TENDANCE BAISSIERE":
        resultats.append("🔴 Rechercher prioritairement les SELL.")
            
    # 9. DECISION DU MOTEUR SMC
    resultats.append("📌 SCÉNARIO CONDITIONNEL")

    if direction_bos is None:
        resultats.append("⛔ NO TRADE : BOS absent.")

    elif not idm["balayage"]:
        resultats.append("⏳ ATTENTE : balayage de l'IDM.")

    elif idm["confirmation"]:
        resultats.append(
            "✅ ENTRÉE CONFIRMÉE PAR ENGLOBEMENT."
        )

    else:
        resultats.append(
            "✅ ENTRÉE DIRECTE POSSIBLE APRÈS REJET IDM."
        )

    # 10. SCENARIO SELL
    if (
        situation_marche == "TENDANCE BAISSIERE"
        and direction_bos == "BAISSIER"
        and idm["balayage"]
        and tendance == "BAISSIERE"
        and creux
    ):
        resultats.append("🔴 SCÉNARIO SELL")

        if idm["confirmation"]:
            resultats.append(
                "Entrée après confirmation par englobement."
            )
        else:
            resultats.append(
                "Entrée directe après clôture du rejet IDM."
            )

        if idm["meche"] is not None:
            resultats.append(
                f"🛑 SL indicatif au-dessus de : {idm['meche']:.5f}"
            )

        for i, niveau in enumerate(tp_sell, start=1):
            resultats.append(f"🎯 TP{i} : {niveau:.5f}")

    # 11. SCENARIO BUY
    elif (
        situation_marche == "TENDANCE HAUSSIERE"
        and direction_bos == "HAUSSIER"
        and idm["balayage"]
        and tendance == "HAUSSIERE"
        and sommets
    ):
        resultats.append("🟢 SCÉNARIO BUY")

        if idm["confirmation"]:
            resultats.append(
                "Entrée après confirmation par englobement."
            )
        else:
            resultats.append(
                "Entrée directe après clôture du rejet IDM."
            )

        if idm["meche"] is not None:
            resultats.append(
                f"🛑 SL indicatif au-dessous de : {idm['meche']:.5f}"
            )

        for i, niveau in enumerate(tp_buy, start=1):
            resultats.append(f"🎯 TP{i} : {niveau:.5f}")

    else:
        resultats.append(
            "⏳ Aucun signal : attendre l'alignement BOS + IDM + structure."
        )

    return "\n".join(resultats)
        
async def testsmc(update: Update, context: ContextTypes.DEFAULT_TYPE):
                                          
    bougies = [
        {"open": 1.1000, "high": 1.1010, "low": 1.0990, "close": 1.1005},
        {"open": 1.1005, "high": 1.1020, "low": 1.1000, "close": 1.1015},
        {"open": 1.1015, "high": 1.1030, "low": 1.1010, "close": 1.1025},
        {"open": 1.1025, "high": 1.1040, "low": 1.1020, "close": 1.1035},
        {"open": 1.1035, "high": 1.1060, "low": 1.1030, "close": 1.1045},
        {"open": 1.1045, "high": 1.1040, "low": 1.1020, "close": 1.1025},
        {"open": 1.1025, "high": 1.1030, "low": 1.1010, "close": 1.1020},
        {"open": 1.1020, "high": 1.1040, "low": 1.1020, "close": 1.1030},
        {"open": 1.1030, "high": 1.1080, "low": 1.1040, "close": 1.1070},
        {"open": 1.1070, "high": 1.1070, "low": 1.1050, "close": 1.1060},
        {"open": 1.1060, "high": 1.1060, "low": 1.1030, "close": 1.1040},
        {"open": 1.1040, "high": 1.1050, "low": 1.1020, "close": 1.1030},
        {"open": 1.1030, "high": 1.1090, "low": 1.1030, "close": 1.1080},
        {"open": 1.1080, "high": 1.1080, "low": 1.1040, "close": 1.1060},
        {"open": 1.1060, "high": 1.1070, "low": 1.1010, "close": 1.1015},
    ]

    resultat = analyser_smc(bougies)

    await update.message.reply_text(
        "🧪 TEST DU MOTEUR SMC\n\n"
        + resultat
        + "\n\n⚠️ Données fictives : aucun signal réel."
    )
    
    
async def demo(update: Update, context: ContextTypes.DEFAULT_TYPE):

    bougies = [
        {"open": 1.1000, "high": 1.1010, "low": 1.0990, "close": 1.1005},
        {"open": 1.1005, "high": 1.1020, "low": 1.1000, "close": 1.1015},
        {"open": 1.1015, "high": 1.1030, "low": 1.1010, "close": 1.1025},
        {"open": 1.1025, "high": 1.1040, "low": 1.1020, "close": 1.1035},
        {"open": 1.1035, "high": 1.1060, "low": 1.1030, "close": 1.1045},
        {"open": 1.1045, "high": 1.1040, "low": 1.1020, "close": 1.1025},
        {"open": 1.1025, "high": 1.1030, "low": 1.1010, "close": 1.1020},
        {"open": 1.1020, "high": 1.1040, "low": 1.1020, "close": 1.1030},
        {"open": 1.1030, "high": 1.1080, "low": 1.1040, "close": 1.1070},
        {"open": 1.1070, "high": 1.1070, "low": 1.1050, "close": 1.1060},
        {"open": 1.1060, "high": 1.1060, "low": 1.1030, "close": 1.1040},
        {"open": 1.1040, "high": 1.1050, "low": 1.1020, "close": 1.1030},
        {"open": 1.1030, "high": 1.1090, "low": 1.1030, "close": 1.1080},
        {"open": 1.1080, "high": 1.1080, "low": 1.1040, "close": 1.1060},
        {"open": 1.1060, "high": 1.1070, "low": 1.1010, "close": 1.1015},
    ]

    resultat = analyser_smc(bougies)
    await update.message.reply_text(
        "🧪 TEST DU MOTEUR SMC\n"
        "Actif fictif : EURUSD\n"
        "Timeframe : M15\n\n"
        + resultat
        + "\n\n⚠️ Données fictives : aucun signal réel."
         )
def repondre_conversation(message):

    message = message.lower().strip()

    if any(mot in message for mot in ["bonjour", "salut", "coucou"]):
        return "👋 Bonjour ! Ravi de vous retrouver. Prêt pour une nouvelle analyse SMC ?"

    elif any(mot in message for mot in ["bonsoir", "bonne soirée"]):
        return "🌙 Bonsoir ! Bienvenue sur SMC AI TRADER. Comment puis-je vous aider ?"

    elif "merci" in message:
        return "😊 Avec plaisir ! Restez discipliné et prudent dans votre trading."

    elif any(mot in message for mot in ["bonne nuit", "dors bien"]):
        return "🌙 Bonne nuit ! Reposez-vous bien. À bientôt !"

    elif any(mot in message for mot in ["comment vas-tu", "ça va", "comment tu vas"]):
        return "🤖 Je fonctionne parfaitement, merci ! Et vous, prêt pour le marché ?"

    elif any(mot in message for mot in ["au revoir", "à bientôt", "bye"]):
        return "👋 À bientôt ! Gardez toujours une bonne discipline de trading."

    elif any(mot in message for mot in ["qui es-tu", "présente-toi", "ton nom"]):
        return "🤖 Je suis SMC AI TRADER, votre assistant d'analyse spécialisé en Smart Money Concepts sur M15."

    else:
        return None


def analyser_capture_gemini(chemin):

    if not client_gemini:
        return "❌ Clé API Gemini introuvable."

    try:
        with open(chemin, "rb") as fichier:
            image_bytes = fichier.read()

        image = types.Part.from_bytes(
            data=image_bytes,
            mime_type="image/jpeg"
        )

        prompt = """
        Tu es un analyste technique spécialisé en Smart Money Concepts (SMC).

        Analyse cette capture d'écran MT5 avec rigueur.
        Réponds en français et reste concis.

        RÈGLES OBLIGATOIRES :

        1. STRUCTURE :
        Identifie HH, HL, LH et LL.
        Distingue la tendance précédente de la dynamique actuelle.

        2. BOS ET CHoCH :
        Identifie les cassures uniquement si elles sont visibles.
        Une cassure doit être confirmée par une clôture au-delà du niveau, pas seulement par une mèche.
        Si la clôture est illisible, indique "non confirmé".

        3. LIQUIDITÉ :
        Distingue un balayage de liquidité confirmé d'une simple pénétration d'un niveau.

        4. ORDER BLOCK :
        Ne désigne pas automatiquement une zone de support ou résistance comme OB.
        Vérifie qu'elle précède une impulsion significative.

        5. FVG :
        Vérifie l'existence d'un déséquilibre entre trois bougies.
        Ne donne pas de zone approximative comme une certitude.

        6. PREMIUM / DISCOUNT :
        Précise le swing utilisé pour calculer la zone.
        Si les points du swing ne sont pas identifiables, indique "indéterminé".

        7. PRIX :
        N'invente aucun niveau.
        Utilise uniquement les prix réellement lisibles sur l'axe ou les étiquettes.

        FORMAT DE RÉPONSE :

        A. Éléments directement visibles.
        B. Interprétations probables.
        C. Éléments impossibles à confirmer.
        D. Biais possible : BUY, SELL ou INCERTAIN.
        E. Scénario conditionnel : ce qui doit se produire pour confirmer le biais.

        IMPORTANT :
        Un biais n'est pas un signal d'entrée.
        Ne recommande aucune entrée sans confirmation.
        Ne prétends jamais connaître les intentions des institutions.
        Si la capture est insuffisante, dis-le clairement.

        Maximum 1800 caractères.
        """
        

        reponse = client_gemini.models.generate_content(
            model="gemini-3.1-flash-lite",
            contents=[image, prompt]
        )

        return reponse.text or "Aucune analyse retournée."

    except Exception:
        logging.exception("Erreur analyse Gemini")
        return "❌ Impossible d'analyser cette capture."
    
async def recevoir_capture(update: Update, context: ContextTypes.DEFAULT_TYPE):
    photo = update.message.photo[-1]

    fichier = await context.bot.get_file(photo.file_id)

    chemin = f"/tmp/capture_{update.message.message_id}.jpg"

    await fichier.download_to_drive(chemin)


    await update.message.reply_text(
        "🔍 Analyse visuelle en cours..."
    )

    analyse = await asyncio.to_thread(
        analyser_capture_gemini, chemin
    )

    await update.message.reply_text(analyse[:3900])
        
def main():
    if not TOKEN:
        raise RuntimeError("Token Telegram manquant.")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("analyse", analyse)) 
    app.add_handler(CommandHandler("details", details))
    app.add_handler(CommandHandler("actifs", actifs))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("aide", aide))
    app.add_handler(CommandHandler("testsmc", testsmc))
    app.add_handler(CommandHandler("testforex", testforex))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, repondre)
    )
    app.add_handler(CommandHandler("demo", demo))
    app.add_handler(MessageHandler(filters.PHOTO, recevoir_capture))
    app.run_webhook(
        listen="0.0.0.0",
        port=int(os.environ.get("PORT", 10000)),
        url_path=TOKEN,
        webhook_url=f"{os.environ['RENDER_EXTERNAL_URL']}/{TOKEN}",
    )

if __name__ == "__main__":
    main()
