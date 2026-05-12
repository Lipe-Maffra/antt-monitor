from __future__ import annotations

import logging
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from antt_monitor.models.item import AtoItem
from antt_monitor.utils.text import safe_slug


class ReportPDF(FPDF):
    def header(self) -> None:
        self.set_font("ArialUni", "B", 14)
        self.cell(0, 8, "ANTT - Tematica: vinculo novo", new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
        self.ln(2)


class PDFService:
    def __init__(
        self,
        output_dir: Path,
        font_regular: Path,
        font_bold: Path,
        keep_sent_pdfs: bool,
        log_item_details: bool,
    ) -> None:
        self.output_dir = output_dir
        self.font_regular = font_regular
        self.font_bold = font_bold
        self.keep_sent_pdfs = keep_sent_pdfs
        self.log_item_details = log_item_details

    def generate(self, item: AtoItem, tematica_txt: str, cotematica: str, item_key: str) -> Path:
        output_file = self.output_dir / f"{safe_slug(tematica_txt)}_{item.data.isoformat()}_{item_key[:8]}_antt.pdf"

        pdf = ReportPDF()
        self._register_fonts(pdf)
        pdf.add_page()

        pdf.set_font("ArialUni", "", 11)
        pdf.multi_cell(0, 6, f"Tematica: {tematica_txt} (cotematica={cotematica})")

        pdf.ln(2)
        pdf.set_font("ArialUni", "B", 12)
        pdf.cell(0, 8, "Titulo:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("ArialUni", "", 12)
        pdf.multi_cell(0, 8, item.titulo)

        pdf.ln(2)
        pdf.set_font("ArialUni", "B", 12)
        pdf.cell(0, 8, "Data:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("ArialUni", "", 12)
        pdf.cell(0, 8, item.data.strftime("%d/%m/%Y"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.ln(2)
        pdf.set_font("ArialUni", "B", 12)
        pdf.cell(0, 8, "Link:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("ArialUni", "", 12)
        pdf.set_text_color(0, 0, 255)
        pdf.cell(0, 8, text="Abrir documento (ANTT)", link=item.link, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_color(0, 0, 0)

        pdf.set_font("ArialUni", "", 9)
        pdf.multi_cell(0, 5, item.link)

        pdf.output(str(output_file))
        if self.log_item_details:
            logging.info("PDF gerado: %s", output_file)
        else:
            logging.info("PDF temporario gerado para envio.")
        return output_file

    def cleanup(self, pdf_file: Path) -> None:
        if self.keep_sent_pdfs:
            return
        try:
            pdf_file.unlink(missing_ok=True)
        except OSError as exc:
            logging.warning("Nao foi possivel remover o PDF temporario: %s", exc)

    def _register_fonts(self, pdf: FPDF) -> None:
        if "ArialUni" in pdf.fonts:
            return
        pdf.add_font("ArialUni", "", str(self.font_regular))
        pdf.add_font("ArialUni", "B", str(self.font_bold))
