"""
Constantes applicables à travers toute l'application.
"""

# Validation
EMAIL_REGEX = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
PASSWORD_MIN_LENGTH = 6
PASSWORD_MAX_LENGTH = 128

# Téléversements de fichiers (partagé entre l'import CSV et les pièces jointes de requêtes/comparaisons IA)
MAX_FILE_SIZE_MB = 10
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

# AI generation (prompts, comparisons) input validation
MAX_PROMPT_TOKENS = 4000  # Plafond prudent au niveau de l'application, bien en dessous de la fenêtre de contexte réelle de tout modèle

# CSV Import
CSV_REQUIRED_COLUMNS = [
    'Groupe', 'Formateur_NOM', 'Formateur_Prénom',
    'Formateur_mail', 'Eleve_NOM', 'Eleve_Prenom', 'Eleve_Mail'
]

# JWT/Sécurité
ACCESS_TOKEN_EXPIRE_MINUTES = 1440
