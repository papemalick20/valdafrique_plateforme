from datetime import date
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from django.contrib.staticfiles import finders
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.personnel.models import Statut

VERT = colors.HexColor("#1f6f4a")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PDF = "application/pdf"


def resume_criteres(criteres):
    """Critères appliqués, sous forme lisible : [(libellé, valeur), ...]."""
    debut, fin = criteres.get("date_debut"), criteres.get("date_fin")
    if debut and fin:
        periode = f"du {debut:%d/%m/%Y} au {fin:%d/%m/%Y}"
    elif debut:
        periode = f"à partir du {debut:%d/%m/%Y}"
    elif fin:
        periode = f"jusqu'au {fin:%d/%m/%Y}"
    else:
        periode = "toutes les périodes"
    service = criteres.get("service")
    statut = dict(Statut.choices).get(criteres.get("statut"), "Tous")
    return [
        ("Période", periode),
        ("Service", service.nom if service else "Tous les services"),
        ("Statut", statut),
    ]


def nom_fichier(type_rapport, extension):
    return f"rapport_{type_rapport}_{timezone.localdate():%Y-%m-%d}.{extension}"


def en_texte(valeur):
    if valeur is None or valeur == "":
        return "—"
    if isinstance(valeur, date):
        return valeur.strftime("%d/%m/%Y")
    if isinstance(valeur, Decimal):
        return f"{valeur:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    return str(valeur)


# ---------- Excel ----------

def generer_excel(titre, criteres, en_tetes, lignes, auteur):
    classeur = Workbook()
    feuille = classeur.active
    feuille.title = titre[:31]

    feuille["A1"] = f"Rapport : {titre}"
    feuille["A1"].font = Font(size=14, bold=True, color="1F6F4A")
    ligne_courante = 2
    for libelle, valeur in criteres:
        feuille.cell(row=ligne_courante, column=1, value=f"{libelle} : {valeur}")
        ligne_courante += 1
    maintenant = timezone.localtime()
    feuille.cell(
        row=ligne_courante, column=1,
        value=f"Généré le {maintenant:%d/%m/%Y à %H:%M} par {auteur}",
    ).font = Font(italic=True, color="64748B")
    ligne_entete = ligne_courante + 2

    bordure = Side(style="thin", color="D0D7D3")
    cadre = Border(left=bordure, right=bordure, top=bordure, bottom=bordure)
    for numero, en_tete in enumerate(en_tetes, start=1):
        cellule = feuille.cell(row=ligne_entete, column=numero, value=en_tete)
        cellule.font = Font(bold=True, color="FFFFFF")
        cellule.fill = PatternFill("solid", fgColor="1F6F4A")
        cellule.alignment = Alignment(vertical="center", wrap_text=True)
        cellule.border = cadre

    largeurs = [len(en_tete) for en_tete in en_tetes]
    for decalage, ligne in enumerate(lignes, start=1):
        for numero, valeur in enumerate(ligne, start=1):
            if isinstance(valeur, Decimal):
                valeur = float(valeur)
            cellule = feuille.cell(row=ligne_entete + decalage, column=numero, value=valeur)
            cellule.border = cadre
            if isinstance(valeur, date):
                cellule.number_format = "DD/MM/YYYY"
                cellule.alignment = Alignment(horizontal="center")
            elif isinstance(valeur, float):
                cellule.number_format = "0.00"
            largeurs[numero - 1] = max(largeurs[numero - 1], len(en_texte(valeur)))

    for numero, largeur in enumerate(largeurs, start=1):
        feuille.column_dimensions[get_column_letter(numero)].width = min(max(largeur + 3, 12), 45)
    feuille.freeze_panes = feuille.cell(row=ligne_entete + 1, column=1)
    if lignes:
        feuille.auto_filter.ref = (
            f"A{ligne_entete}:{get_column_letter(len(en_tetes))}{ligne_entete + len(lignes)}"
        )

    tampon = BytesIO()
    classeur.save(tampon)
    return tampon.getvalue()


# ---------- PDF ----------

class _CanvasNumerote(canvas.Canvas):
    """Canvas qui écrit « Page x / y » en bas de chaque page."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._etats = []

    def showPage(self):
        self._etats.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._etats)
        for etat in self._etats:
            self.__dict__.update(etat)
            self._pied(total)
            super().showPage()
        super().save()

    def _pied(self, total):
        largeur, _ = landscape(A4)
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(1.5 * cm, 1 * cm, "Valdafrique · Plateforme de gestion des personnels")
        self.drawRightString(largeur - 1.5 * cm, 1 * cm, f"Page {self._pageNumber} / {total}")


def _logo():
    chemin = finders.find("img/logo.jpeg")
    if not chemin:
        return None
    largeur, hauteur = ImageReader(chemin).getSize()
    haut = 1.4 * cm
    return Image(chemin, width=min(haut * largeur / hauteur, 5 * cm), height=haut)


def generer_pdf(titre, criteres, en_tetes, lignes, auteur):
    tampon = BytesIO()
    format_page = landscape(A4)
    document = SimpleDocTemplate(
        tampon, pagesize=format_page, leftMargin=1.5 * cm, rightMargin=1.5 * cm,
        topMargin=1.5 * cm, bottomMargin=1.8 * cm,
        title=f"{titre} – Valdafrique", author=auteur,
    )
    styles = getSampleStyleSheet()
    s_titre = ParagraphStyle("titre", parent=styles["Title"], fontSize=16, alignment=0,
                             textColor=VERT, spaceAfter=4)
    s_info = ParagraphStyle("info", parent=styles["Normal"], fontSize=9, leading=12,
                            textColor=colors.HexColor("#334155"))
    s_cellule = ParagraphStyle("cellule", parent=styles["Normal"], fontSize=8, leading=10)
    s_entete = ParagraphStyle("entete", parent=s_cellule, fontName="Helvetica-Bold",
                              textColor=colors.white)

    maintenant = timezone.localtime()
    texte_info = [Paragraph(f"Rapport : {escape(titre)}", s_titre)]
    texte_info += [Paragraph(f"<b>{escape(l)}</b> : {escape(v)}", s_info) for l, v in criteres]
    texte_info.append(Paragraph(
        f"Généré le {maintenant:%d/%m/%Y à %H:%M} par {escape(auteur)}", s_info))

    logo = _logo()
    if logo:
        entete = Table([[logo, texte_info]], colWidths=[5.5 * cm, None])
        entete.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                    ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        elements = [entete]
    else:
        elements = texte_info
    elements.append(Spacer(1, 0.5 * cm))

    if not lignes:
        elements.append(Paragraph("Aucun résultat pour ces critères.", s_info))
    else:
        donnees = [[Paragraph(escape(e), s_entete) for e in en_tetes]]
        donnees += [[Paragraph(escape(en_texte(v)), s_cellule) for v in ligne] for ligne in lignes]

        poids = []
        for numero, en_tete in enumerate(en_tetes):
            longueur = max([len(en_tete)] + [len(en_texte(l[numero])) for l in lignes[:200]])
            poids.append(min(max(longueur, 6), 28))
        utile = format_page[0] - 3 * cm
        largeurs = [utile * p / sum(poids) for p in poids]

        tableau = Table(donnees, colWidths=largeurs, repeatRows=1)
        tableau.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), VERT),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6f4")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d0d7d3")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(tableau)
        elements.append(Spacer(1, 0.3 * cm))
        elements.append(Paragraph(f"<b>Total : {len(lignes)} ligne{'s' if len(lignes) > 1 else ''}</b>", s_info))

    document.build(elements, canvasmaker=_CanvasNumerote)
    return tampon.getvalue()