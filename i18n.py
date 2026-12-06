"""Textes fixes de l'interface, par langue.

Le français est obligatoire. L'anglais et l'arménien sont facultatifs : une page
n'est construite que si la langue est listée dans data/site.json → "langues".
Textes arméniens : à faire relire par un locuteur avant toute mise en ligne.
"""

LANGUES = ("fr", "en", "hy")

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")

UI = {
    "fr": {
        "nom_langue": "Français",
        "evitement": "Aller au contenu",
        "nav": "Navigation principale",
        "nav_langues": "Langues",
        "carte": "La carte",
        "horaires": "Horaires",
        "venir": "Nous trouver",
        "reserver": "Réserver une table",
        "appeler": "Appeler",
        "vege": "Végétarien",
        "ferme": "Fermé",
        "jour": "Jour",
        "midi": "Midi",
        "soir": "Soir",
        "adresse": "Adresse",
        "telephone": "Téléphone",
        "ecrire": "Écrire",
        "mentions": "Mentions légales",
        "fictif": "Restaurant fictif : site de test, aucune réservation réelle.",
        "prix_note": "Prix nets, service compris.",
        "introuvable_titre": "Page introuvable",
        "introuvable_texte": "Cette page n'existe pas ou a été déplacée.",
        "retour": "Retour à l'accueil",
        "jours": dict(zip(JOURS, ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"))),
    },
    "en": {
        "nom_langue": "English",
        "evitement": "Skip to content",
        "nav": "Main navigation",
        "nav_langues": "Languages",
        "carte": "Menu",
        "horaires": "Opening hours",
        "venir": "Find us",
        "reserver": "Book a table",
        "appeler": "Call",
        "vege": "Vegetarian",
        "ferme": "Closed",
        "jour": "Day",
        "midi": "Lunch",
        "soir": "Dinner",
        "adresse": "Address",
        "telephone": "Phone",
        "ecrire": "Email us",
        "mentions": "Legal notice",
        "fictif": "Fictional restaurant: test website, no real bookings.",
        "prix_note": "Prices include service.",
        "introuvable_titre": "Page not found",
        "introuvable_texte": "This page does not exist or has moved.",
        "retour": "Back to home page",
        "jours": dict(zip(JOURS, ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"))),
    },
    "hy": {
        "nom_langue": "Հայերեն",
        "evitement": "Անցնել բովանդակությանը",
        "nav": "Հիմնական նավարկություն",
        "nav_langues": "Լեզուներ",
        "carte": "Ճաշացանկ",
        "horaires": "Աշխատանքային ժամեր",
        "venir": "Ինչպես գտնել մեզ",
        "reserver": "Ամրագրել սեղան",
        "appeler": "Զանգահարել",
        "vege": "Բուսակերային",
        "ferme": "Փակ է",
        "jour": "Օր",
        "midi": "Ճաշ",
        "soir": "Ընթրիք",
        "adresse": "Հասցե",
        "telephone": "Հեռախոս",
        "ecrire": "Գրել մեզ",
        "mentions": "Իրավական տեղեկություններ",
        "fictif": "Հորինված ռեստորան․ փորձնական կայք։",
        "prix_note": "Գները ներառում են սպասարկումը։",
        "introuvable_titre": "Էջը չի գտնվել",
        "introuvable_texte": "Այս էջը գոյություն չունի կամ տեղափոխվել է։",
        "retour": "Վերադառնալ գլխավոր էջ",
        "jours": dict(zip(JOURS, ("Երկուշաբթի", "Երեքշաբթի", "Չորեքշաբթի", "Հինգշաբթի", "Ուրբաթ", "Շաբաթ", "Կիրակի"))),
    },
}


def format_prix(prix: float, langue: str) -> str:
    """12 → « 12 € » ; 7.5 → « 7,50 € » (fr, hy) ou « €7.50 » (en)."""
    entier = float(prix).is_integer()
    if langue == "en":
        return f"€{prix:.0f}" if entier else f"€{prix:.2f}"
    montant = f"{prix:.0f}" if entier else f"{prix:.2f}".replace(".", ",")
    return f"{montant} €"
