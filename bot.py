
import os
import logging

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

MARCHES = ["EURUSD", "FLIPX1", "FX V20"]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔥 BIENVENUE SUR SMC AI TRADER !\n\n"
        "Ton assistant spécialisé en Smart Money Concepts.\n\n"
        "📊 Timeframe principal : M15\n"
        "📈 Marchés : EURUSD, FLIPX1, FX V20\n\n"
        "Tape /aide pour découvrir mes fonctions."
    )

async def analyse(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📊 DEMANDE D'ANALYSE REÇUE\n\n"
        "Marchés suivis : EURUSD, FLIPX1 et FX V20.\n"
        "Timeframe : M15.\n\n"
        "⚙️ Le moteur d'analyse SMC est en construction.\n"
        "La connexion aux données de marché n'est pas encore active.\n\n"
        "Aucun signal BUY ou SELL ne sera inventé."
    )

async def actifs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📈 MARCHÉS DISPONIBLES\n\n"
        "1. EURUSD\n"
        "2. FLIPX1\n"
        "3. FX V20\n\n"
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
    question = update.message.text.lower()

    for mot, reponse in REPONSES.items():
        if mot in question:
            await update.message.reply_text(reponse)
            return

    await update.message.reply_text(
        "🤖 J'ai reçu ta question !\n\n"
        "Je suis encore en apprentissage. "
        "Pour le moment, je peux expliquer les bases "
        "du SMC : BOS, CHoCH, FVG, Order Blocks "
        "et liquidité.\n\n"
        "Essaie /aide pour voir mes commandes."
    )

def main():
    if not TOKEN:
        raise RuntimeError("Token Telegram manquant.")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("analyse", analyse))
    app.add_handler(CommandHandler("actifs", actifs))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("aide", aide))

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, repondre)
    )

    app.run_webhook(
        listen="0.0.0.0",
        port=int(os.environ.get("PORT", 10000)),
        url_path=TOKEN,
        webhook_url=f"{os.environ['RENDER_EXTERNAL_URL']}/{TOKEN}",
    )

if __name__ == "__main__":
    main()
