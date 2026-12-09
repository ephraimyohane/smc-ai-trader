
from flask import Flask, request, jsonify

app = Flask(__name__)

stockage_bougies = {}

@app.route("/")
def accueil():
    return "SMC AI TRADER - Serveur actif"

@app.route("/bougies", methods=["POST"])
def recevoir_bougies():
    donnees = request.get_json(silent=True)

    if not donnees:
        return jsonify({"erreur": "Aucune donnée reçue"}), 400

    symbole = donnees.get("symbole")
    timeframe = donnees.get("timeframe")
    bougies = donnees.get("bougies", [])

    if not symbole or not isinstance(bougies, list) or not bougies:
        return jsonify({"erreur": "Données invalides"}), 400

    for i, bougie in enumerate(bougies):
        if not isinstance(bougie, dict) or not all(
            k in bougie for k in ["open", "high", "low", "close"]
        ):
            return jsonify({"erreur": f"Bougie {i+1} incomplète"}), 400

        try:
            ouverture = float(bougie["open"])
            sommet = float(bougie["high"])
            creux = float(bougie["low"])
            cloture = float(bougie["close"])
        except (TypeError, ValueError):
            return jsonify({"erreur": f"Valeurs invalides bougie {i+1}"}), 400

        if (
            sommet < max(ouverture, cloture)
            or creux > min(ouverture, cloture)
            or sommet < creux
        ):
            return jsonify({"erreur": f"Bougie {i+1} invalide"}), 400

    stockage_bougies[symbole] = {
        "timeframe": timeframe,
        "bougies": bougies[-100:]
    }

    return jsonify({
        "statut": "reception_reussie",
        "symbole": symbole,
        "timeframe": timeframe,
        "nombre_bougies": len(bougies[-100:])
    })

@app.route("/bougies/<path:symbole>", methods=["GET"])
def obtenir_bougies(symbole):
    donnees = stockage_bougies.get(symbole)

    if not donnees:
        return jsonify({"erreur": "Aucune bougie disponible"}), 404

    return jsonify({
        "symbole": symbole,
        "timeframe": donnees["timeframe"],
        "nombre_bougies": len(donnees["bougies"]),
        "bougies": donnees["bougies"]
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
