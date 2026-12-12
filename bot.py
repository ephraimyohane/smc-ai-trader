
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

        
    # =====================================
    # 1. RECUPERATION DES BOUGIES EUR/USD
    # =====================================

    await update.message.reply_text(
        "⏳ Récupération des bougies EUR/USD et GBP/USD M15..."
    )

    bougies_m15, erreur_m15 = recuperer_bougies_forex(
        "EUR/USD",
        intervalle="15min"
    )

    if erreur_m15:
        await update.message.reply_text(
            f"❌ Erreur EUR/USD : {erreur_m15}"
        )
        return

    # =====================================
    # 2. RECUPERATION DES BOUGIES GBP/USD
    # =====================================

    bougies_gbp_m15, erreur_gbp_m15 = recuperer_bougies_forex(
        "GBP/USD",
        intervalle="15min"
    )

    if erreur_gbp_m15:
        await update.message.reply_text(
            f"❌ Erreur GBP/USD : {erreur_gbp_m15}"
        )
        return

    # =====================================
    # 3. VERIFICATION DES DONNEES
    # =====================================

    if len(bougies_m15) < 20:
        await update.message.reply_text(
            "❌ EUR/USD : données M15 insuffisantes."
        )
        return

    if len(bougies_gbp_m15) < 20:
        await update.message.reply_text(
            "❌ GBP/USD : données M15 insuffisantes."
        )
        return

    await update.message.reply_text(
        f"✅ EUR/USD : {len(bougies_m15)} bougies M15.\n"
        f"✅ GBP/USD : {len(bougies_gbp_m15)} bougies M15."
    )

    # =====================================
    # 4. ANALYSE SMC EUR/USD
    # =====================================

    rapport_eur = analyser_smc(bougies_m15)

    # =====================================
    # 5. ANALYSE SMC GBP/USD
    # =====================================

    rapport_gbp = analyser_smc(bougies_gbp_m15)

    # =====================================
    # 6. SAUVEGARDE DES DEUX RAPPORTS
    # =====================================

    rapport_complet = (
        "════════════════════\n"
        "📊 ANALYSE SMC — EUR/USD\n"
        "════════════════════\n\n"
        f"{rapport_eur}\n\n"
        "════════════════════\n"
        "📊 ANALYSE SMC — GBP/USD\n"
        "════════════════════\n\n"
        f"{rapport_gbp}"
    )

    context.user_data["dernier_rapport"] = rapport_complet

    # =====================================
    # 7. ENVOI DES RESULTATS
    # =====================================

    await update.message.reply_text(
        "✅ Analyses SMC EUR/USD et GBP/USD terminées."
    )

    await update.message.reply_text(
        "📊 ANALYSE EUR/USD\n\n" + rapport_eur
    )

    await update.message.reply_text(
        "📊 ANALYSE GBP/USD\n\n" + rapport_gbp
        )
    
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
        "rejet": False,
        "meche": None,
        "confirmation": False,
        "message": "En attente d'un IDM valide."
    }

    if (
        len(bougies) < 2
        or niveau_idm is None
        or indice_bos is None
        or indice_bos < 0
        or indice_bos >= len(bougies) - 1
    ):
        return resultat

    if direction_bos not in ("HAUSSIER", "BAISSIER"):
        return resultat

    # Examiner les 5 dernières bougies clôturées,
    # uniquement après le BOS.
    debut = max(indice_bos + 1, len(bougies) - 5)

    balayage_index = None

    for i in range(debut, len(bougies)):

        bougie = bougies[i]

        if direction_bos == "HAUSSIER":
            if bougie["low"] < niveau_idm:
                balayage_index = i

        elif direction_bos == "BAISSIER":
            if bougie["high"] > niveau_idm:
                balayage_index = i

    if balayage_index is None:
        resultat["message"] = "En attente du balayage IDM."
        return resultat

    resultat["balayage"] = True

    bougie_bal = bougies[balayage_index]

    if direction_bos == "HAUSSIER":
        resultat["meche"] = bougie_bal["low"]
    else:
        resultat["meche"] = bougie_bal["high"]

    # Vérifier la réintégration du niveau IDM.
    rejet_index = None

    for i in range(balayage_index, len(bougies)):

        cloture = bougies[i]["close"]

        if direction_bos == "HAUSSIER":
            if cloture > niveau_idm:
                rejet_index = i

        elif direction_bos == "BAISSIER":
            if cloture < niveau_idm:
                rejet_index = i

    if rejet_index is None:
        resultat["message"] = (
            "⚠️ Balayage IDM détecté, "
            "mais rejet non confirmé."
        )
        return resultat

    # Vérifier que le rejet reste valide sur la dernière bougie.
    derniere_cloture = bougies[-1]["close"]

    if direction_bos == "HAUSSIER":
        rejet_valide = derniere_cloture > niveau_idm
    else:
        rejet_valide = derniere_cloture < niveau_idm

    if not rejet_valide:
        resultat["message"] = (
            "⚠️ Balayage détecté, mais réintégration "
            "non maintenue. Attente d'une nouvelle confirmation."
        )
        return resultat

    resultat["rejet"] = True

    # Englobement : bonus facultatif.
    precedente = bougies[rejet_index - 1]
    actuelle = bougies[rejet_index]

    if direction_bos == "HAUSSIER":

        englobante = (
            precedente["close"] < precedente["open"]
            and actuelle["close"] > actuelle["open"]
            and actuelle["open"] <= precedente["close"]
            and actuelle["close"] >= precedente["open"]
        )

    else:

        englobante = (
            precedente["close"] > precedente["open"]
            and actuelle["close"] < actuelle["open"]
            and actuelle["open"] >= precedente["close"]
            and actuelle["close"] <= precedente["open"]
        )

    resultat["confirmation"] = englobante

    if englobante:
        resultat["message"] = (
            "✅ Balayage IDM et rejet confirmés "
            "avec englobement."
        )
    else:
        resultat["message"] = (
            "✅ Balayage IDM et rejet confirmés."
        )

    return resultat
    
def extraire_swings_smc(bougies):

    sommets = []
    creux = []

    for i in range(2, len(bougies) - 2):

        bougie = bougies[i]

        if all(
            bougie["high"] > bougies[j]["high"]
            for j in range(i - 2, i + 3)
            if j != i
        ):
            sommets.append((i, bougie["high"]))

        if all(
            bougie["low"] < bougies[j]["low"]
            for j in range(i - 2, i + 3)
            if j != i
        ):
            creux.append((i, bougie["low"]))

    return sommets, creux

def detecter_choch(bougies):

    if len(bougies) < 12:
        return "Données insuffisantes pour analyser le CHoCH."

    sommets, creux = extraire_swings_smc(bougies)

    if len(sommets) < 2 or len(creux) < 2:
        return "Structure insuffisante pour confirmer un CHoCH."

    # =====================================
    # 1. DETERMINER LA TENDANCE ACTUELLE
    # =====================================

    def determiner_tendance(highs, lows):

        if len(highs) < 2 or len(lows) < 2:
            return "NEUTRE"

        dernier_high = highs[-1][1]
        ancien_high = highs[-2][1]

        dernier_low = lows[-1][1]
        ancien_low = lows[-2][1]

        if dernier_high > ancien_high and dernier_low > ancien_low:
            return "HAUSSIERE"

        if dernier_high < ancien_high and dernier_low < ancien_low:
            return "BAISSIERE"

        return "NEUTRE"

    tendance_actuelle = determiner_tendance(
        sommets,
        creux
    )

    # =====================================
    # 2. RECHERCHER UN CHOCH HISTORIQUE
    # =====================================

    debut = max(1, len(bougies) - 30)

    choch_detecte = None

    for i in range(debut, len(bougies)):

        # Un swing doit être confirmé avant
        # de pouvoir servir de niveau structurel.
        limite = i - 2

        highs = [
            swing for swing in sommets
            if swing[0] <= limite
        ]

        lows = [
            swing for swing in creux
            if swing[0] <= limite
        ]

        tendance = determiner_tendance(
            highs,
            lows
        )

        precedente = bougies[i - 1]
        actuelle = bougies[i]

        # CHoCH BAISSIER
        if tendance == "HAUSSIERE" and lows:

            niveau_protege = lows[-1][1]

            if (
                precedente["close"] >= niveau_protege
                and actuelle["close"] < niveau_protege
            ):

                choch_detecte = (
                    f"🔴 CHoCH BAISSIER confirmé : "
                    f"cassure du creux protégé à "
                    f"{niveau_protege:.5f} "
                    f"(bougie {i + 1})."
                )

        # CHoCH HAUSSIER
        elif tendance == "BAISSIERE" and highs:

            niveau_protege = highs[-1][1]

            if (
                precedente["close"] <= niveau_protege
                and actuelle["close"] > niveau_protege
            ):

                choch_detecte = (
                    f"🟢 CHoCH HAUSSIER confirmé : "
                    f"cassure du sommet protégé à "
                    f"{niveau_protege:.5f} "
                    f"(bougie {i + 1})."
                )

    # =====================================
    # 3. RESULTAT FINAL
    # =====================================

    if choch_detecte:
        return choch_detecte

    return (
        f"Aucun CHoCH récent détecté. "
        f"Tendance : {tendance_actuelle}."
)

def analyser_smc(bougies):
    """
    Moteur SMC simplifié M15.
    Structure + CHoCH + BOS + IDM + balayage + rejet.
    Englobement = bonus.
    """

    if len(bougies) < 20:
        return "Données insuffisantes : au moins 20 bougies M15 nécessaires."

    resultats = []

    # 1. STRUCTURE DU MARCHE
    sommets, creux = extraire_swings_smc(bougies)

    if len(sommets) < 2 or len(creux) < 2:
        return "Structure insuffisante pour analyser le marché."

    dernier_high = sommets[-1][1]
    ancien_high = sommets[-2][1]

    dernier_low = creux[-1][1]
    ancien_low = creux[-2][1]

    tendance = "NEUTRE"

    if dernier_high > ancien_high and dernier_low > ancien_low:
        tendance = "HAUSSIERE"

    elif dernier_high < ancien_high and dernier_low < ancien_low:
        tendance = "BAISSIERE"

    resultats.append(f"📊 Structure M15 : {tendance}")
    resultats.append(
        f"🔎 Sommets : {ancien_high:.5f} → {dernier_high:.5f}"
    )
    resultats.append(
        f"🔎 Creux : {ancien_low:.5f} → {dernier_low:.5f}"
    )

    # 2. CHOCH
    resultat_choch = detecter_choch(bougies)
    resultats.append(resultat_choch)

    # 3. DETECTION DU BOS RECENT
    direction_bos = None
    niveau_bos = None
    indice_bos = None

    debut = max(3, len(bougies) - 6)

    for i in range(debut, len(bougies)):

        precedente = bougies[i - 1]
        actuelle = bougies[i]

        sommets_connus = [
            s for s in sommets if s[0] <= i - 3
        ]

        creux_connus = [
            c for c in creux if c[0] <= i - 3
        ]

        if sommets_connus:
            niveau = sommets_connus[-1][1]

            if (
                precedente["close"] <= niveau
                and actuelle["close"] > niveau
            ):
                direction_bos = "HAUSSIER"
                niveau_bos = niveau
                indice_bos = i

        if creux_connus:
            niveau = creux_connus[-1][1]

            if (
                precedente["close"] >= niveau
                and actuelle["close"] < niveau
            ):
                direction_bos = "BAISSIER"
                niveau_bos = niveau
                indice_bos = i

    if direction_bos == "HAUSSIER":
        resultats.append(
            f"🟢 BOS HAUSSIER confirmé : {niveau_bos:.5f}"
        )

    elif direction_bos == "BAISSIER":
        resultats.append(
            f"🔴 BOS BAISSIER confirmé : {niveau_bos:.5f}"
        )

    else:
        resultats.append("Aucun BOS récent confirmé.")
  
 
    
    # 4. SELECTION DYNAMIQUE DE L'IDM

    niveau_idm = None
    indice_idm = None

    if direction_bos == "BAISSIER":

        # Retrouver le creux qui vient d'être cassé.
        creux_casses = [
            c for c in creux
            if abs(c[1] - niveau_bos) < 0.00000001
            and c[0] < indice_bos
        ]

        if creux_casses:

            indice_creux_casse = creux_casses[-1][0]

            # Chercher le dernier sommet interne
            # entre le creux cassé et le BOS.
            candidats = [
                s for s in sommets
                if indice_creux_casse < s[0] < indice_bos
            ]

            if candidats:
                indice_idm, niveau_idm = candidats[-1]

    elif direction_bos == "HAUSSIER":

        # Retrouver le sommet qui vient d'être cassé.
        sommets_casses = [
            s for s in sommets
            if abs(s[1] - niveau_bos) < 0.00000001
            and s[0] < indice_bos
        ]

        if sommets_casses:

            indice_sommet_casse = sommets_casses[-1][0]

            # Chercher le dernier creux interne
            # entre le sommet cassé et le BOS.
            candidats = [
                c for c in creux
                if indice_sommet_casse < c[0] < indice_bos
            ]

            if candidats:
                indice_idm, niveau_idm = candidats[-1]

    if niveau_idm is not None:
        resultats.append(
            f"📍 IDM dynamique : {niveau_idm:.5f}"
        )
    else:
        resultats.append(
            "IDM non identifié : aucun swing interne pertinent."
    )
            
            
    # 5. DETECTION DU BALAYAGE ET DU REJET
    idm = detecter_idm(
        bougies,
        direction_bos,
        niveau_idm,
        indice_bos
    )

    resultats.append(idm["message"])

    if idm["meche"] is not None:
        resultats.append(
            f"📍 Mèche du balayage : {idm['meche']:.5f}"
        )

    # 6. CALCUL DE L'ATR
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

    atr = sum(plages[-14:]) / len(plages[-14:])

    dernier_prix = bougies[-1]["close"]

    # 7. CALCUL DES OBJECTIFS TP
    distance_min = atr * 0.5

    niveaux_tp_sell = sorted(
        [
            c[1] for c in creux
            if c[1] < dernier_prix - distance_min
        ],
        reverse=True
    )

    niveaux_tp_buy = sorted(
        [
            s[1] for s in sommets
            if s[1] > dernier_prix + distance_min
        ]
    )

    tp_sell = []
    tp_buy = []

    for niveau in niveaux_tp_sell:

        if not tp_sell or abs(niveau - tp_sell[-1]) >= distance_min:
            tp_sell.append(niveau)

        if len(tp_sell) == 3:
            break

    for niveau in niveaux_tp_buy:

        if not tp_buy or abs(niveau - tp_buy[-1]) >= distance_min:
            tp_buy.append(niveau)

        if len(tp_buy) == 3:
            break

    # 8. COHERENCE DE LA STRUCTURE
    structure_ok = False

    if direction_bos == "HAUSSIER":

        structure_ok = (
            tendance == "HAUSSIERE"
            or "CHoCH HAUSSIER confirmé" in resultat_choch
        )

    elif direction_bos == "BAISSIER":

        structure_ok = (
            tendance == "BAISSIERE"
            or "CHoCH BAISSIER confirmé" in resultat_choch
        )

    # 9. SCORE TECHNIQUE
    score = 0

    if structure_ok:
        score += 20

    if direction_bos is not None:
        score += 25

    if niveau_idm is not None:
        score += 15

    if idm["balayage"]:
        score += 20

    if idm["rejet"]:
        score += 10

    if idm["confirmation"]:
        score += 10

    resultats.append(
        f"📊 QUALITÉ DU SETUP : {score}/100"
    )

    if score >= 90:
        resultats.append("⭐ Configuration technique renforcée.")
    elif score >= 70:
        resultats.append("✅ Configuration technique intéressante.")
    elif score >= 60:
        resultats.append("⚠️ Configuration de qualité limitée.")
    else:
        resultats.append("⏳ Configuration insuffisante.")

    # 10. DECISION FINALE
    entree_valide = (
        direction_bos is not None
        and niveau_idm is not None
        and structure_ok
        and idm["balayage"]
        and idm["rejet"]
    )

    resultats.append("📌 DÉCISION SMC")

    if not entree_valide:

        if direction_bos is None:
            resultats.append("⏳ ATTENTE : BOS non confirmé.")

        elif not structure_ok:
            resultats.append(
                "⏳ ATTENTE : structure et direction du BOS non alignées."
            )

        elif niveau_idm is None:
            resultats.append("⏳ ATTENTE : IDM non identifié.")

        elif not idm["balayage"]:
            resultats.append("⏳ ATTENTE : balayage IDM.")

        elif not idm["rejet"]:
            resultats.append("⏳ ATTENTE : rejet du niveau IDM.")

        return "\n".join(resultats)

    # 11. SCENARIO SELL
    if direction_bos == "BAISSIER":

        resultats.append("🔴 SCÉNARIO SELL VALIDÉ")

        if idm["confirmation"]:
            resultats.append(
                "⭐ Englobement baissier : confirmation renforcée."
            )
        else:
            resultats.append(
                "Rejet baissier confirmé sans englobement."
            )

        sl = idm["meche"] + atr * 0.1

        resultats.append(f"📍 Prix de référence : {dernier_prix:.5f}")
        resultats.append(f"🛑 SL indicatif : {sl:.5f}")

        if tp_sell:
            for i, niveau in enumerate(tp_sell, start=1):
                resultats.append(f"🎯 TP{i} : {niveau:.5f}")
        else:
            resultats.append(
                f"🎯 TP1 indicatif ATR : {dernier_prix - atr * 1.5:.5f}"
            )
            resultats.append(
                f"🎯 TP2 indicatif ATR : {dernier_prix - atr * 2.5:.5f}"
            )

    # 12. SCENARIO BUY
    elif direction_bos == "HAUSSIER":

        resultats.append("🟢 SCÉNARIO BUY VALIDÉ")

        if idm["confirmation"]:
            resultats.append(
                "⭐ Englobement haussier : confirmation renforcée."
            )
        else:
            resultats.append(
                "Rejet haussier confirmé sans englobement."
            )

        sl = idm["meche"] - atr * 0.1

        resultats.append(f"📍 Prix de référence : {dernier_prix:.5f}")
        resultats.append(f"🛑 SL indicatif : {sl:.5f}")

        if tp_buy:
            for i, niveau in enumerate(tp_buy, start=1):
                resultats.append(f"🎯 TP{i} : {niveau:.5f}")
        else:
            resultats.append(
                f"🎯 TP1 indicatif ATR : {dernier_prix + atr * 1.5:.5f}"
            )
            resultats.append(
                f"🎯 TP2 indicatif ATR : {dernier_prix + atr * 2.5:.5f}"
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
        Tu es un analyste SMC spécialisé dans le scalping M15,
        notamment sur les indices synthétiques.

        Analyse uniquement ce qui est réellement visible.
        Sois logique, rigoureux et très concis.

        LOGIQUE SMC OBLIGATOIRE :

        1. STRUCTURE
        - Haussière : HH + HL.
        - Baissière : LH + LL.
        - Distingue tendance principale et correction.
        - Si ambiguë : structure neutre.

        2. BOS
        - Identifie le dernier BOS pertinent.
        - Confirmation uniquement par clôture au-delà du swing.
        - Une mèche seule ne confirme jamais un BOS.
        - Sans BOS identifiable : pas de signal d'entrée.

        3. IDM
        - IDM = dernière correction validée par la structure.
        - Après BOS haussier : rechercher le dernier creux correctif.
        - Après BOS baissier : rechercher le dernier sommet correctif.
        - Ne jamais inventer un niveau.

        4. LIQUIDITÉ ET SWEEP
        - Repère les liquidités au-dessus des sommets
          et sous les creux.
        - Vérifie si le prix a réellement balayé l'IDM
          ou un niveau de liquidité identifiable.
        - Distingue balayage confirmé et simple cassure.

        5. MÈCHE DE REJET
        - Recherche une mèche de rejet après le sweep.
        - Pour BUY : rejet haussier après balayage sous le niveau.
        - Pour SELL : rejet baissier après balayage au-dessus.
        - Une mèche isolée ne suffit pas à confirmer une entrée.

        6. OB ET FVG
        - OB uniquement si une impulsion significative le valide.
        - FVG uniquement si les trois bougies le confirment.
        - Ces éléments sont secondaires et non obligatoires.

        7. DÉCISION
        - BUY : structure et BOS haussiers, puis sweep
          pertinent et rejet haussier confirmé.
        - SELL : structure et BOS baissiers, puis sweep
          pertinent et rejet baissier confirmé.
        - Sinon : ATTENTE ou INCERTAIN.
        - Ne confonds jamais biais et signal d'entrée.

        RÈGLES DE PRUDENCE
        - Ne fabrique aucun prix ni aucune confirmation.
        - Si un niveau est illisible, indique-le.
        - Ne prétends pas connaître les intentions institutionnelles.
        - Sur les indices synthétiques, rappelle que les
          mouvements sont imprévisibles.
        - Un scénario conditionnel est préférable à une
          fausse certitude.

        FORMAT DE RÉPONSE :
        STRUCTURE : ...
        BOS : ...
        IDM : ...
        LIQUIDITÉ / SWEEP : ...
        REJET : ...
        DÉCISION : BUY / SELL / ATTENTE
        CONDITION : ...

        Maximum 900 caractères.
        Réponds en français, sans longs paragraphes.
        """

        reponse = client_gemini.models.generate_content(
            model="gemini-3.1-flash-lite",
            contents=[image, prompt]
        )
        

        return reponse.text or "Aucune analyse retournée."

    
    except Exception as erreur:
        logging.exception("Erreur analyse Gemini")
        return (
            f"❌ Erreur Gemini : "
            f"{type(erreur).__name__}: {erreur}"
        )
        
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
