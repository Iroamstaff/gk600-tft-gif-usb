"""Words drawn on the screens, in French and English."""

LABELS = {
    "fr": {
        "effects": "Effets", "effect": "Effet {}", "off": "Éteint",
        "colours": "Couleurs", "connect": "Connexion", "config": "Réglages",
        "layout": "Disposition", "brightness": "Luminosité", "speed": "Vitesse",
        "volume": "Volume", "language": "Langue", "system": "Système",
        "chinese": "Chinois", "english": "Anglais",
    },
    "en": {
        "effects": "Effect", "effect": "Effect {}", "off": "Turn off",
        "colours": "Colour", "connect": "Connect", "config": "Config",
        "layout": "Layout", "brightness": "Brightness", "speed": "Speed",
        "volume": "Volume", "language": "Language", "system": "System",
        "chinese": "Chinese", "english": "English",
    },
}


def effect_labels(lang):
    t = LABELS[lang]
    return [t["effect"].format(i) for i in range(1, 20)] + [t["off"]]
