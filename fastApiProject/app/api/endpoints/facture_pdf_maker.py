import os
from fastapi import APIRouter, status, Security, BackgroundTasks
from fastapi.responses import FileResponse
from datetime import datetime
from app.api.dependencies import get_current_user, check_user_role
from app.crud.facture_crud import FactureCRUD
from app.models.facture_model import FactureCreate
from app.utilitaires.utf8_fpdf import FPDF_UTF8

router = APIRouter()
facture_crud = FactureCRUD()

def cleanup_file(file_path: str):
    """Supprime le PDF après l'envoi."""
    if os.path.exists(file_path):
        os.remove(file_path)

class FactureStyledPDF(FPDF_UTF8):
    def draw_frame(self):
        self.rect(15, 95, 180, 100)

@router.post("/factures/pdf", status_code=201)
async def create_facture_pdf(
    background_tasks: BackgroundTasks,
    current_user=Security(get_current_user),
    facture_data: FactureCreate = None
):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext"])

    # Crée la facture
    facture = facture_crud.create_facture(
        emetteur_id=current_user.organism_id,
        client_slug=facture_data.client_slug,
        lignes=[l.dict() for l in facture_data.lignes]
    )
    # Génération PDF identique à ton code existant
    pdf = FactureStyledPDF()
    pdf.add_page()
    pdf.set_margins(15, 15, 15)

    # HEADER
    pdf.rect(15, 15, 25, 25)
    pdf.set_xy(15, 25)
    pdf.set_font("Arial", "B", 10)
    pdf.cell(25, 5, "LOGO", align="C")
    pdf.set_xy(100, 15)
    pdf.set_font("Arial", "B", 40)
    pdf.cell(95, 30, "Facture", align="R", ln=True)

    # Date et numéro
    pdf.set_font("Arial", "", 11)
    pdf.set_xy(15, 50)
    pdf.cell(0, 10, f"Date : {datetime.now().strftime('%d/%m/%Y')}")
    pdf.set_x(120)
    pdf.cell(40, 10, "facture numero :")
    pdf.line(155, 58, 195, 58)
    pdf.set_xy(155, 50)
    pdf.cell(40, 10, facture["numero"], align="C")
    pdf.line(15, 65, 195, 65)

    # Adresses
    pdf.ln(20)
    y_addr = pdf.get_y()
    pdf.set_font("Arial", "B", 12)
    pdf.set_x(15)
    pdf.cell(90, 8, "Emetteur")
    pdf.set_x(120)
    pdf.cell(90, 8, "Destinataire", ln=True)

    pdf.set_font("Arial", "", 10)
    pdf.set_x(15)
    pdf.multi_cell(80, 5,
        f"{facture['emetteur']['nom']}\n"
        f"{facture['emetteur']['contact']}\n"
        f"{facture['emetteur']['adresse']}\n"
        f"{facture['emetteur']['code_postal']} {facture['emetteur']['ville']}"
    )
    pdf.set_xy(120, y_addr + 8)
    pdf.multi_cell(80, 5,
        f"{facture['client']['nom']}\n"
        f"{facture['client']['contact']}\n"
        f"{facture['client']['adresse']}\n"
        f"{facture['client']['code_postal']} {facture['client']['ville']}"
    )

    # Tableau lignes
    pdf.set_y(y_addr + 35)
    pdf.draw_frame()
    pdf.set_font("Arial", "I", 10)
    pdf.set_x(20)
    pdf.cell(85, 8, "Description")
    pdf.cell(30, 8, "prix unitaire", align="R")
    pdf.cell(25, 8, "quantité", align="C")
    pdf.cell(35, 8, "total", align="R", ln=True)
    pdf.line(20, pdf.get_y(), 190, pdf.get_y())

    pdf.set_font("Arial", "", 10)
    for ligne in facture["lignes"]:
        pdf.set_x(20)
        pdf.cell(85, 8, ligne["description"])
        pdf.cell(30, 8, f"{ligne['prix']:.2f}$", align="R")
        pdf.cell(25, 8, str(ligne["quantite"]), align="C")
        pdf.cell(35, 8, f"{(ligne['prix']*ligne['quantite']):.2f}$", align="R", ln=True)

    # Totaux
    pdf.set_y(200)
    f_y = pdf.get_y()
    pdf.set_xy(120, f_y)
    totaux = [
        ("Total HT :", f"{facture['total_ht']:.2f}$"),
        ("Tva 20% :", f"{facture['tva']:.2f}$"),
        ("Remise :", "0.00$"),
        ("Total Ttc :", f"{facture['total_ttc']:.2f}$")
    ]
    for label, val in totaux:
        pdf.set_x(120)
        pdf.set_font("Arial", "B" if "Ttc" in label else "", 10)
        pdf.cell(35, 8, label)
        pdf.cell(35, 8, val, align="R")
        pdf.line(160, pdf.get_y() + 6, 190, pdf.get_y() + 6)
        pdf.ln(8)

    # Sauvegarde PDF
    file_path = f"facture_{facture['numero']}.pdf"
    pdf.output(file_path)
    background_tasks.add_task(cleanup_file, file_path)

    return FileResponse(file_path, filename=file_path, media_type="application/pdf")
