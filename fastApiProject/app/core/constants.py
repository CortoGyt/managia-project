"""
Constantes applicables à travers toute l'application.
"""

# Validation
EMAIL_REGEX = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
PASSWORD_MIN_LENGTH = 6
PASSWORD_MAX_LENGTH = 128

# File uploads (partagé entre  CSV import & AI prompt/comparison attachments)
MAX_FILE_SIZE_MB = 10
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
ALLOWED_CSV_TYPES = ['text/csv', 'application/vnd.ms-excel', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet']

# AI generation (prompts, comparisons) input validation
MAX_PROMPT_TOKENS = 4000  # Conservative app-level cap, well below any model's actual context window

# CSV Import
CSV_REQUIRED_COLUMNS = [
    'Groupe', 'Formateur_NOM', 'Formateur_Prénom',
    'Formateur_mail', 'Eleve_NOM', 'Eleve_Prenom', 'Eleve_Mail'
]

# JWT/Security
ACCESS_TOKEN_EXPIRE_MINUTES = 1440
REFRESH_TOKEN_EXPIRE_DAYS = 7

# API Response codes
HTTP_VALIDATION_ERROR = 422
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
HTTP_CONFLICT = 409
HTTP_INTERNAL_ERROR = 500
