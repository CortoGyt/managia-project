"""Sessions Actives : message quand la liste est vide. Tout ou rien."""
import sys
from pathlib import Path

f = Path("components/settings/dashboard/fetchSessions.tsx")
if not f.is_file():
    sys.exit("À lancer depuis reactapp. Rien modifié.")
src = f.read_text(encoding="utf-8")

if "Aucune session à afficher." in src:
    sys.exit("Abandon : le message est déjà présent. Rien modifié.")
ancre = (
    '      <Accordion type="single" collapsible>\n'
    '        {filteredSessions.map((session) => (\n'
)
if src.count(ancre) != 1:
    sys.exit(f"Abandon : repère trouvé {src.count(ancre)} fois au lieu de 1. Rien modifié.")
message = (
    '      {filteredSessions.length === 0 && (\n'
    '        <p className="font-normal text-gray-600">Aucune session à afficher.</p>\n'
    '      )}\n'
    '\n'
)
f.write_text(src.replace(ancre, message + ancre), encoding="utf-8")
print("Message « Aucune session à afficher. » ajouté.")
