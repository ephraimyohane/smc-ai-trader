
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

MARCHES = ["EURUSD", "FLIPX1", "FLIPX2", "FLIPX3", "FLIPX4", "FLIPX5", "FX V20"] 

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
def calculer_ranges_sessions(bougies):

    sessions = {
        "ASIE": (2, 9),
        "LONDRES": (9, 14),
        "NEW YORK": (14, 20)
    }

    ranges = {}

    if not bougies:
        return ranges

    date_reference = bougies[-1]["datetime"].date()
    heure_actuelle = bougies[-1]["datetime"].hour

    bougies_jour = [
        b for b in bougies
        if b["datetime"].date() == date_reference
    ]

    for nom, (debut, fin) in sessions.items():

        if heure_actuelle < fin:
            ranges[nom] = None
            continue

        bougies_session = [
            b for b in bougies_jour
            if debut <= b["datetime"].hour < fin
        ]

        if bougies_session:
            ranges[nom] = {
                "high": max(b["high"] for b in bougies_session),
                "low": min(b["low"] for b in bougies_session)
            }
        else:
            ranges[nom] = None

    return ranges
def analyser_contexte_h1(bougies_h1):

    if len(bougies_h1) < 7:
        return {
            "tendance": "NEUTRE",
            "sommets": [],
            "creux": []
        }

    sommets = []
    creux = []

    # Identification des swings H1
    for i in range(2, len(bougies_h1) - 2):

        bougie = bougies_h1[i]

        if all(
            bougie["high"] > bougies_h1[j]["high"]
            for j in range(i - 2, i + 3) if j != i
        ):
            sommets.append(bougie["high"])

        if all(
            bougie["low"] < bougies_h1[j]["low"]
            for j in range(i - 2, i + 3) if j != i
        ):
            creux.append(bougie["low"])

    # Détermination de la tendance H1
    tendance = "NEUTRE"

    if len(sommets) >= 2 and len(creux) >= 2:

        if sommets[-1] > sommets[-2] and creux[-1] > creux[-2]:
            tendance = "HAUSSIERE"

        elif sommets[-1] < sommets[-2] and creux[-1] < creux[-2]:
            tendance = "BAISSIERE"

    return {
        "tendance": tendance,
        "sommets": sommets,
        "creux": creux
    }
    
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
        "Récupération des données H1 et M15."
    )

        # Récupération M15
    bougies_m15, erreur_m15 = recuperer_bougies_forex(
        "EUR/USD",
        intervalle="15min"
    )

    await update.message.reply_text("✅ Récupération M15 terminée.")

    # Récupération H1
    bougies_h1, erreur_h1 = recuperer_bougies_forex(
        "EUR/USD",
        intervalle="1h"
    )

    await update.message.reply_text("✅ Récupération H1 terminée.")

    # Vérification des erreurs
    if erreur_m15:
        await update.message.reply_text(
            f"❌ Erreur M15 : {erreur_m15}"
        )
        return

    if erreur_h1:
        await update.message.reply_text(
            f"❌ Erreur H1 : {erreur_h1}"
        )
        return

    # Vérification des données
    if not bougies_m15 or len(bougies_m15) < 20:
        await update.message.reply_text(
            "❌ Données M15 insuffisantes."
        )
        return

    if not bougies_h1 or len(bougies_h1) < 20:
        await update.message.reply_text(
            "❌ Données H1 insuffisantes."
        )
        return

        # Analyse H1 et M15
    contexte_h1 = analyser_contexte_h1(bougies_h1)
    tendance_h1 = contexte_h1["tendance"]

    await update.message.reply_text(
        "✅ Analyse du contexte H1 terminée."
    )

    rapport_complet = analyser_smc(bougies_m15, tendance_h1)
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

    h1 = extraire("Tendance H1").upper()
    m15 = extraire("Tendance :").upper()

    divergence = (
        "⚠️ DIVERGENCE H1 / M15 : prudence, les tendances sont opposées."
        if (
            ("BAISSIER" in h1 and "HAUSSIER" in m15)
            or ("HAUSSIER" in h1 and "BAISSIER" in m15)
        )
        else "✅ H1 et M15 : tendances alignées."
    )

    debut_scenario = next(
        (
            i for i, ligne in enumerate(lignes)
            if "📌 SCÉNARIO CONDITIONNEL" in ligne
        ),
        None

    )

    if debut_scenario is not None:
        scenario = "\n".join(lignes[debut_scenario + 1:])
    else:
        scenario = "Aucun scénario disponible."
    rapport = (
        "🤖 SMC AI TRADER\n"
        "📊 EUR/USD — M15\n\n"
        "🌍 CONTEXTE\n"
        f"📊 H1 : {extraire('Tendance H1').split(':')[-1].strip()}\n"
        f"📈 M15 : {extraire('Tendance :').split('Tendance :')[-1].strip()}\n"
        f"📍 {extraire('Zone actuelle :')}\n\n"
        "🎯 DÉCISION\n"
        f"{extraire('Signal :')}\n"
        f"{extraire('Score :')}\n"
        f"{extraire('Niveau :')}\n\n"
        "📌 SCÉNARIO À SURVEILLER\n"
        f"{scenario}"
    )
    await update.message.reply_text(rapport)

        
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
    
def detecter_idm(bougies):

    if len(bougies) < 7:
        return "Données insuffisantes pour détecter un IDM."

    historique = bougies[-7:-1]

    ancien_high = max(b["high"] for b in historique)
    ancien_low = min(b["low"] for b in historique)

    derniere = bougies[-1]

    # Prise de liquidité au-dessus d'un sommet interne
    if (
        derniere["high"] > ancien_high
        and derniere["close"] < ancien_high
    ):
        return (
            "🎯 IDM potentiel : prise de liquidité au-dessus "
            "d'un sommet interne."
        )

    # Prise de liquidité sous un creux interne
    if (
        derniere["low"] < ancien_low
        and derniere["close"] > ancien_low
    ):
        return (
            "🎯 IDM potentiel : prise de liquidité sous "
            "un creux interne."
        )

    return "Aucun IDM potentiel détecté."

        
def detecter_order_blocks(bougies):

    if len(bougies) < 5:
        return ["Données insuffisantes pour détecter les OB."]

    order_blocks = []

    # Examiner les 20 dernières bougies
    debut = max(1, len(bougies) - 21)

    for i in range(debut, len(bougies) - 1):

        bougie = bougies[i]
        suivante = bougies[i + 1]

        direction = None

        # OB haussier
        if (
            bougie["close"] < bougie["open"]
            and suivante["close"] > suivante["open"]
            and suivante["close"] > bougie["high"]
        ):
            direction = "HAUSSIER"

        # OB baissier
        elif (
            bougie["close"] > bougie["open"]
            and suivante["close"] < suivante["open"]
            and suivante["close"] < bougie["low"]
        ):
            direction = "BAISSIER"

        if direction is None:
            continue

        haut = bougie["high"]
        bas = bougie["low"]

        invalide = False
        mitige = False

        # Vérifier les bougies suivantes
        for j in range(i + 2, len(bougies)):

            apres = bougies[j]

            if direction == "HAUSSIER":

                if apres["close"] < bas:
                    invalide = True
                    break

                if (
                    apres["low"] <= haut
                    and apres["high"] >= bas
                ):
                    mitige = True

            else:

                if apres["close"] > haut:
                    invalide = True
                    break

                if (
                    apres["high"] >= bas
                    and apres["low"] <= haut
                ):
                    mitige = True

        if invalide:
            continue

        etat = "MITIGÉ" if mitige else "VALIDE"

        order_blocks.append({
            "direction": direction,
            "etat": etat,
            "haut": haut,
            "bas": bas,
            "indice": i
        })

    # Garder les 3 OB les plus récents
    order_blocks = sorted(
        order_blocks,
        key=lambda ob: ob["indice"],
        reverse=True
    )[:3]

    resultats_ob = []

    for ob in order_blocks:

        symbole = (
            "🟢" if ob["direction"] == "HAUSSIER"
            else "🔴"
        )

        resultats_ob.append(
            f"{symbole} OB {ob['direction']} "
            f"{ob['etat']} : {ob['bas']} - {ob['haut']}"
        )

    if not resultats_ob:
        resultats_ob.append(
            "Aucun OB récent et non invalidé détecté."
        )

    return resultats_ob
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
            
def decider_smc(
    zone_marche,
    tendance,
    choch,
    balayage,
    ob,
    fvg,
    bos_haussier=False,
    bos_baissier=False
):
    zone_marche = (zone_marche or "").upper()
    tendance = (tendance or "").upper()
    tendance = tendance.replace("BAISSIERE", "BAISSIER").replace("HAUSSIERE", "HAUSSIER")
    choch = (choch or "").upper()
    balayage = (balayage or "").upper()
    ob = (ob or "").upper()
    fvg = (fvg or "").upper()

    # Détermination de la direction
    direction = None
    strategie = "INDETERMINEE"

    if bos_haussier and bos_baissier:
        return {
            "signal": "NO TRADE",
            "strategie": "CONTRADICTION",
            "score": 0,
            "niveau": "BOS HAUSSIER ET BAISSIER SIMULTANES",
            "raisons": ["BOS contradictoires."]
        }

    elif bos_haussier:
        direction = "BUY"

    elif bos_baissier:
        direction = "SELL"

    elif choch == "HAUSSIER":
        direction = "BUY"

    elif choch == "BAISSIER":
        direction = "SELL"

    elif tendance == "HAUSSIER":
        direction = "BUY"

    elif tendance == "BAISSIER":
        direction = "SELL"

    # Calcul du score
    score = 0
    raisons = []

    direction_smc = None

    if direction == "BUY":
        direction_smc = "HAUSSIER"
    elif direction == "SELL":
        direction_smc = "BAISSIER"

    if direction is None:
        raisons.append("Direction du marché indéterminée.")

    else:
        # BOS : 25 points
        if (
            (direction == "BUY" and bos_haussier)
            or (direction == "SELL" and bos_baissier)
        ):
            score += 25
        else:
            raisons.append("BOS non confirmé : condition obligatoire.")

        # Tendance : 15 points
        if tendance == direction_smc:
            score += 15
        else:
            raisons.append("Tendance non alignée.")

        # CHoCH : 10 points
        if choch == direction_smc:
            score += 10

        # Balayage de liquidité : 20 points
        if balayage == direction_smc:
            score += 20
        else:
            raisons.append("Balayage de liquidité non confirmé.")

        # Order Block : 15 points
        if ob == direction_smc:
            score += 15
        else:
            raisons.append("Order Block aligné non détecté.")

        # FVG : 10 points
        if fvg == direction_smc:
            score += 10
        else:
            raisons.append("FVG aligné non détecté.")

             # Premium / Discount : 5 points
        if (
            (direction == "BUY" and zone_marche == "DISCOUNT")
            or (direction == "SELL" and zone_marche == "PREMIUM")
        ):
            score += 5
        else:
            if zone_marche == "DISCOUNT":
                raisons.append(
                    f"DISCOUNT favorable aux BUY, mais direction actuelle {direction}."
                )
            elif zone_marche == "PREMIUM":
                raisons.append(
                    f"PREMIUM favorable aux SELL, mais direction actuelle {direction}."
                )
            else:
                raisons.append("Zone Premium/Discount indéterminée.")   
    # Détermination de la stratégie
    if direction is not None:
        if (
            (direction == "BUY" and tendance == "BAISSIER")
            or (direction == "SELL" and tendance == "HAUSSIER")
        ):
            strategie = "REVERSAL"
        else:
            strategie = "CONTINUATION"

    # Classification finale
    bos_confirme = (
        (direction == "BUY" and bos_haussier)
        or (direction == "SELL" and bos_baissier)
    )

    if not bos_confirme:
        signal = "NO TRADE"
        niveau = "BOS ABSENT — ATTENTE"

    elif score >= 70:
        signal = direction
        niveau = "CONFIGURATION FAVORABLE"

    elif score >= 60:
        signal = direction
        niveau = "FAIBLE CONFLUENCE — PRUDENCE"

    else:
        signal = "NO TRADE"
        niveau = "CONFIRMATIONS INSUFFISANTES"

    return {
        "signal": signal,
        "strategie": strategie,
        "score": score,
        "niveau": niveau,
        "raisons": raisons
            }
    

def detecter_wick(bougies):
    if len(bougies) < 2:
        return None, "Données insuffisantes pour détecter les Wicks."

    derniere = bougies[-1]

    ouverture = derniere["open"]
    fermeture = derniere["close"]
    maximum = derniere["high"]
    minimum = derniere["low"]

    corps = abs(fermeture - ouverture)
    meche_haute = maximum - max(ouverture, fermeture)
    meche_basse = min(ouverture, fermeture) - minimum
    amplitude = maximum - minimum

    if amplitude <= 0:
        return None, "Bougie sans amplitude exploitable."

    # Éviter les divisions par zéro
    reference_corps = max(corps, amplitude * 0.05)

    # Rejet haussier : longue mèche inférieure
    wick_haussier = (
        meche_basse >= 2 * reference_corps
        and meche_basse >= amplitude * 0.50
        and fermeture > minimum + amplitude * 0.60
    )

    # Rejet baissier : longue mèche supérieure
    wick_baissier = (
        meche_haute >= 2 * reference_corps
        and meche_haute >= amplitude * 0.50
        and fermeture < minimum + amplitude * 0.40
    )

    if wick_haussier and not wick_baissier:
        return "HAUSSIER", (
            "🟢 WICK HAUSSIER : rejet détecté sous les prix."
        )

    elif wick_baissier and not wick_haussier:
        return "BAISSIER", (
            "🔴 WICK BAISSIER : rejet détecté au-dessus des prix."
        )

    return None, "Aucune mèche de rejet significative détectée."
            
def analyser_smc(bougies, tendance_h1="NEUTRE"):
    """
    Analyse une liste de bougies OHLC.
    Chaque bougie contient : open, high, low, close.
    """

    if len(bougies) < 7:
        return "Il faut au moins 7 bougies pour commencer l'analyse."

    resultats = []  
  # Analyse des ranges des sessions
    ranges_sessions = calculer_ranges_sessions(bougies)

    resultats.append("🌍 RANGES DES SESSIONS")

    for nom, niveaux in ranges_sessions.items():
        if niveaux:
            resultats.append(
                f"{nom} : Haut {niveaux['high']:.5f} | "
                f"Bas {niveaux['low']:.5f}"
            )
        else:
            resultats.append(f"{nom} : données insuffisantes")
    # Détection des balayages des ranges
    dernieres_bougies = bougies[-3:]

    resultats.append("🔎 BALAYAGES DES SESSIONS")

    directions_sweeps_sessions = set()

    for nom, niveaux in ranges_sessions.items():

        if not niveaux:
            continue

        sweep_high = any(
            b["high"] > niveaux["high"]
            and b["close"] < niveaux["high"]
            for b in dernieres_bougies
        )

        sweep_low = any(
            b["low"] < niveaux["low"]
            and b["close"] > niveaux["low"]
            for b in dernieres_bougies
        )

        if sweep_high:
            directions_sweeps_sessions.add("BAISSIER")
            resultats.append(
                f"⚠️ {nom} : liquidité haute balayée"
            )

        elif sweep_low:
            directions_sweeps_sessions.add("HAUSSIER")
            resultats.append(
                f"⚠️ {nom} : liquidité basse balayée"
            )

        else:
            resultats.append(
                f"{nom} : aucun balayage confirmé"
            )
  # Détection des mèches de rejet
    wick_direction, resultat_wick = detecter_wick(bougies)

    resultats.append(resultat_wick)
  # Détection des Order Blocks
    resultats_ob = detecter_order_blocks(bougies)
    resultats.extend(resultats_ob)

    ob_direction = None

    for message in reversed(resultats_ob):
        if "OB BAISSIER VALIDE" in message:
            ob_direction = "BAISSIER"
            break

        elif "OB HAUSSIER VALIDE" in message:
            ob_direction = "HAUSSIER"
            break
    #  Détection de l'IDM
    resultat_idm = detecter_idm(bougies)
    resultats.append(resultat_idm)

    # Détection du CHoCH
    resultat_choch = detecter_choch(bougies)
    choch_direction = None

    if "CHoCH BAISSIER potentiel" in resultat_choch:
        choch_direction = "BAISSIER"

    elif "CHoCH HAUSSIER potentiel" in resultat_choch:
        choch_direction = "HAUSSIER"

    resultats.append(resultat_choch)
    # 1. Identification des swings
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
            # Calcul de l'ATR sur 14 bougies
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

    atr = sum(plages[-periodes_atr:]) / periodes_atr
            # Préparation des niveaux de liquidité avec filtre ATR
    distance_min = atr * 0.5

    niveaux_tp_sell = sorted(
        set(
            niveau for niveau in creux
            if niveau < bougies[-1]["close"] - distance_min
            and niveau != creux[-1]
        ),
        reverse=True
    )

    niveaux_tp_buy = sorted(
        set(
            niveau for niveau in sommets
            if niveau > bougies[-1]["close"] + distance_min
            and niveau != sommets[-1]
        )
    )

        # Sélection des TP avec espacement minimal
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
    # Détection Premium / Discount
    zone_marche = "INDETERMINEE"

    if sommets and creux:
        swing_high = sommets[-1]
        swing_low = creux[-1]

        if swing_high > swing_low:
            equilibrium = (swing_high + swing_low) / 2
            prix_actuel = bougies[-1]["close"]

            resultats.append("📊 ZONE PREMIUM / DISCOUNT")
            resultats.append(f"Equilibrium : {equilibrium:.5f}")

            if prix_actuel > equilibrium:
                zone_marche = "PREMIUM"
                resultats.append(
                    "🔴 Zone PREMIUM : contexte favorable aux ventes."
                )

            elif prix_actuel < equilibrium:
                zone_marche = "DISCOUNT"
                resultats.append(
                    "🟢 Zone DISCOUNT : contexte favorable aux achats."
                )

            else:
                zone_marche = "EQUILIBRIUM"
                resultats.append(
                    "🟡 Zone EQUILIBRIUM : prix à 50 %."
                )

        resultats.append("📍 STRUCTURE DU MARCHÉ")

    if sommets:
        resultats.append(f"Dernier swing high : {sommets[-1]}")

    if creux:
        resultats.append(f"Dernier swing low : {creux[-1]}")

    
        # Détermination de la tendance
    tendance = "NEUTRE"

    if len(sommets) >= 2 and len(creux) >= 2:

        if sommets[-1] > sommets[-2] and creux[-1] > creux[-2]:
            tendance = "HAUSSIERE"

        elif sommets[-1] < sommets[-2] and creux[-1] < creux[-2]:
            tendance = "BAISSIERE" 
            
    # 2. Détection historique des BOS sur les 5 dernières bougies
    bos_haussier = False
    bos_baissier = False
    niveau_bos = None
    direction_bos = None

    debut = max(1, len(bougies) - 5)

    for i in range(debut, len(bougies)):

        precedente = bougies[i - 1]
        actuelle = bougies[i]

        sommets_connus = []
        creux_connus = []

        # Recherche des swings déjà confirmés avant la bougie i
        for j in range(2, i - 2):

            bougie = bougies[j]

            if all(
                bougie["high"] > bougies[k]["high"]
                for k in range(j - 2, j + 3) if k != j
            ):
                sommets_connus.append(bougie["high"])

            if all(
                bougie["low"] < bougies[k]["low"]
                for k in range(j - 2, j + 3) if k != j
            ):
                creux_connus.append(bougie["low"])

        # BOS haussier
        if sommets_connus:
            dernier_sommet = sommets_connus[-1]

            if (
                precedente["close"] <= dernier_sommet
                and actuelle["close"] > dernier_sommet
            ):
                bos_haussier = True
                bos_baissier = False
                direction_bos = "HAUSSIER"
                niveau_bos = dernier_sommet

        # BOS baissier
        if creux_connus:
            dernier_creux = creux_connus[-1]

            if (
                precedente["close"] >= dernier_creux
                and actuelle["close"] < dernier_creux
            ):
                bos_baissier = True
                bos_haussier = False
                direction_bos = "BAISSIER"
                niveau_bos = dernier_creux

    if direction_bos == "HAUSSIER":
        resultats.append(
            f"🟢 BOS HAUSSIER récent confirmé au-dessus de {niveau_bos:.5f}"
        )

    elif direction_bos == "BAISSIER":
        resultats.append(
            f"🔴 BOS BAISSIER récent confirmé sous {niveau_bos:.5f}"
        )

    else:
        resultats.append(
            "Aucun BOS confirmé dans les 5 dernières bougies."
        )
        
    # 3. Détection du FVG le plus récent
    fvg_detecte = False
    fvg_direction = None

    for i in range(len(bougies) - 1, 1, -1):
        premiere = bougies[i - 2]
        troisieme = bougies[i]

        if premiere["high"] < troisieme["low"]:
            fvg_direction = "HAUSSIER"
            resultats.append(
                f"🟢 FVG haussier récent : "
                f"{premiere['high']} - {troisieme['low']}"
            )
            fvg_detecte = True
            break

        elif premiere["low"] > troisieme["high"]:
            fvg_direction = "BAISSIER"
            resultats.append(
                f"🔴 FVG baissier récent : "
                f"{troisieme['high']} - {premiere['low']}"
            )
            fvg_detecte = True
            break

    if not fvg_detecte:
        resultats.append("Aucun FVG détecté.")

    
    # 4. Détection des balayages de liquidité
    
    historique = bougies[-6:-1]

    ancien_high = max(b["high"] for b in historique)
    ancien_low = min(b["low"] for b in historique)

    derniere = bougies[-1]

    # Balayage baissier au-dessus des sommets
    sweep_baissier = (
        derniere["high"] > ancien_high
        and derniere["close"] < ancien_high
    )

    # Balayage haussier sous les creux
    sweep_haussier = (
        derniere["low"] < ancien_low
        and derniere["close"] > ancien_low
    )
    balayage_direction = None

    if sweep_baissier:
        balayage_direction = "BAISSIER"

    elif sweep_haussier:
        balayage_direction = "HAUSSIER"
    if sweep_baissier:
        resultats.append(
            f"🔴 LIQUIDITY SWEEP BAISSIER : balayage au-dessus de {ancien_high}, "
            "puis clôture sous ce niveau."
        )

    elif sweep_haussier:
        resultats.append(
            f"🟢 LIQUIDITY SWEEP HAUSSIER : balayage sous {ancien_low}, "
            "puis clôture au-dessus de ce niveau."
        )

    else:
        resultats.append("Aucun balayage de liquidité détecté.")
            # Fusion des balayages de liquidité
    if len(directions_sweeps_sessions) > 1:
        balayage_direction = None
        resultats.append(
            "⚠️ Balayages de sessions contradictoires : direction non retenue."
        )

    elif len(directions_sweeps_sessions) == 1:
        direction_session = next(iter(directions_sweeps_sessions))

        if balayage_direction is None:
            balayage_direction = direction_session

        elif balayage_direction != direction_session:
            balayage_direction = None
            resultats.append(
                "⚠️ Balayage classique et balayage de session contradictoires."
    )
         # Préparation des variables de décision
    signal_final = decider_smc(
        zone_marche,
        tendance,
        choch_direction,
        balayage_direction,
        ob_direction,
        fvg_direction,
        bos_haussier,
        bos_baissier
    ) 
        # Contrôle de cohérence H1 / M15
    tendance_h1 = (tendance_h1 or "").upper()
    tendance_h1 = tendance_h1.replace("BAISSIERE", "BAISSIER")
    tendance_h1 = tendance_h1.replace("HAUSSIERE", "HAUSSIER")

    if (
        (signal_final["signal"] == "BUY" and tendance_h1 == "BAISSIER")
        or
        (signal_final["signal"] == "SELL" and tendance_h1 == "HAUSSIER")
    ):
        signal_final["signal"] = "NO TRADE"
        signal_final["niveau"] = "CONFLIT H1 / M15"
        signal_final["raisons"].append(
            "Tendance H1 opposée au signal M15."
        )

    
    resultats.append("🎯 DÉCISION DU MOTEUR SMC")
    resultats.append(f"Signal : {signal_final['signal']}")
    resultats.append(f"Stratégie : {signal_final['strategie']}")
    resultats.append(f"Score : {signal_final['score']}/100")
    resultats.append(f"Niveau : {signal_final['niveau']}")

    for raison in signal_final["raisons"]:
        resultats.append(f"⚠️ {raison}")
        
    # Préparation du contexte
    resultats.append(f"📊 Tendance H1 : {tendance_h1}")
    resultats.append("🧠 CONTEXTE DE MARCHÉ")
    resultats.append(f"Zone actuelle : {zone_marche}")
    resultats.append("⚠️ La zone Premium/Discount ne constitue pas un signal d'entrée.") 
    
            # SCENARIO CONDITIONNEL
    resultats.append("📌 SCÉNARIO CONDITIONNEL")

    tendance_scenario = tendance

    if tendance_scenario == "NEUTRE":
        tendance_scenario = tendance_h1

    if (tendance_scenario or "").upper() == "NEUTRE" and direction_bos:
        tendance_scenario = direction_bos

        tendance_scenario = (tendance_scenario or "").upper()

    if "BAISSIER" in tendance_scenario:
        tendance_scenario = "BAISSIERE"
    elif "HAUSSIER" in tendance_scenario:
        tendance_scenario = "HAUSSIERE"
    else:
        tendance_scenario = "NEUTRE"
    if len(sommets) > 0 and len(creux) > 0:

        dernier_sommet = sommets[-1]
        dernier_creux = creux[-1]

        if tendance_scenario == "BAISSIERE":
            resultats.append("🔴 SCÉNARIO SELL — À SURVEILLER")
            resultats.append(
                f"Condition : clôture M15 sous {dernier_creux:.5f}"
            )
            resultats.append(
                f"SL indicatif : au-dessus de {dernier_sommet:.5f}"
            )

            for i, niveau in enumerate(tp_sell, start=1):
                resultats.append(
                    f"🎯 TP{i} : {niveau:.5f}"
                )

            if not tp_sell:
                resultats.append("Aucun objectif TP structurel disponible.")

        elif tendance_scenario == "HAUSSIERE":
            resultats.append("🟢 SCÉNARIO BUY — À SURVEILLER")
            resultats.append(
                f"Condition : clôture M15 au-dessus de {dernier_sommet:.5f}"
            )
            resultats.append(
                f"SL indicatif : sous {dernier_creux:.5f}"
            )

            for i, niveau in enumerate(tp_buy, start=1):
                resultats.append(
                    f"🎯 TP{i} : {niveau:.5f}"
                )

            if not tp_buy:
                resultats.append("Aucun objectif TP structurel disponible.")

        else:
            resultats.append(
                "Direction H1 et M15 insuffisante pour un scénario."
            )
            

    else:
        resultats.append(
            "Swings insuffisants pour construire un scénario."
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
