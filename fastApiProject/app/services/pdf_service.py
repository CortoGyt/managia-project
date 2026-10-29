import os
import tempfile
import uuid
from datetime import datetime

from app.utilitaires.utf8_fpdf import FPDF_UTF8
from app.utils.timezone_utils import PARIS_TZ


class PdfService:
    def generate_conversation_pdf(self, email: str, dialogues: list) -> str:
        pdf = FPDF_UTF8(format='letter')
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        pdf.cell(200, 10, txt="Résumé de votre session Manag'IA", ln=True, align='C')
        pdf.ln(10)

        for dialogue in dialogues:
            pdf.set_font("Arial", size=10)

            created_at = dialogue.get("created_at")
            if isinstance(created_at, datetime):
                formatted_date = created_at.astimezone(PARIS_TZ).strftime("%d/%m/%Y %H:%M:%S")
            elif isinstance(created_at, str):
                try:
                    dt = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                    formatted_date = dt.astimezone(PARIS_TZ).strftime("%d/%m/%Y %H:%M:%S")
                except ValueError:
                    formatted_date = created_at
            else:
                formatted_date = "Inconnue"

            pdf.set_text_color(100, 100, 100)
            pdf.multi_cell(200, 8, txt=f"Date: {formatted_date} | Modèle: {dialogue.get('modelused', 'Inconnu')}", align='L')

            pdf.set_text_color(0, 0, 0)
            pdf.set_font("Arial", "B", 11)
            pdf.multi_cell(200, 8, txt=f"Prompt: {dialogue.get('user_prompt', 'N/A')}", align='L')

            pdf.set_font("Arial", size=11)
            pdf.multi_cell(200, 8, txt=f"Réponse: {dialogue.get('generated_response', 'N/A')}", align='L')

            pdf.ln(5)
            pdf.line(15, pdf.get_y(), 195, pdf.get_y())
            pdf.ln(5)

        # B1 : nom unique dans un répertoire temporaire, pour que deux requêtes
        # concurrentes du même utilisateur n'écrivent/ne suppriment jamais le même fichier.
        file_path = os.path.join(tempfile.gettempdir(), f"managia_resume_{uuid.uuid4().hex}.pdf")
        pdf.output(file_path)
        return file_path
