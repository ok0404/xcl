"""Tests de la logique PDF de l'éditeur (exécutables sans interface graphique).

Lancement : python -m unittest discover -s editeur-pdf/tests -v
"""

from __future__ import annotations

import datetime
import os
import sys
import tempfile
import unittest

import pymupdf
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "app"))

from pdf_core import DocumentPDF, DocumentVide  # noqa: E402


class BaseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp()
        self.a = os.path.join(self.tmp, "a.pdf")
        self.b = os.path.join(self.tmp, "b.pdf")
        self.c = os.path.join(self.tmp, "c.pdf")
        self.fabriquer(self.a, 3, "A")
        self.fabriquer(self.b, 2, "B")
        self.fabriquer(self.c, 1, "C")

    @staticmethod
    def fabriquer(chemin: str, n: int, marque: str) -> None:
        doc = pymupdf.open()
        for i in range(n):
            page = doc.new_page(width=595, height=842)
            page.insert_text((72, 100), f"{marque} page {i + 1}", fontsize=20)
        doc.save(chemin)
        doc.close()


class TestFusion(BaseTest):
    def test_ouverture_fusionne_plusieurs_pdf_dans_lordre(self) -> None:
        d = DocumentPDF()
        d.ouvrir([self.a, self.b, self.c])
        self.assertEqual(d.nb_pages, 6)
        marques = [d.doc.load_page(i).get_text().strip().split()[0] for i in range(6)]
        self.assertEqual(marques, ["A"] * 3 + ["B"] * 2 + ["C"])

    def test_ouvrir_sans_fichier_refuse(self) -> None:
        with self.assertRaises(ValueError):
            DocumentPDF().ouvrir([])

    def test_actions_sans_document_levent_documentvide(self) -> None:
        with self.assertRaises(DocumentVide):
            DocumentPDF().deplacer_page(0, 1)
        with self.assertRaises(DocumentVide):
            DocumentPDF().pixmap_page(0, 100)


class TestStructure(BaseTest):
    def test_deplacement_annulation_et_refaire(self) -> None:
        d = DocumentPDF()
        d.ouvrir([self.a, self.c])
        d.deplacer_page(3, 0)
        self.assertTrue(d.doc.load_page(0).get_text().startswith("C"))
        self.assertTrue(d.modifie)
        self.assertTrue(d.annuler())
        self.assertTrue(d.doc.load_page(0).get_text().startswith("A"))
        self.assertTrue(d.refaire())
        self.assertTrue(d.doc.load_page(0).get_text().startswith("C"))

    def test_suppression_multiple(self) -> None:
        d = DocumentPDF()
        d.ouvrir([self.a, self.c])
        d.supprimer_pages([0, 2])
        self.assertEqual(d.nb_pages, 2)

    def test_deplacement_hors_limites_refuse(self) -> None:
        d = DocumentPDF()
        d.ouvrir([self.a])
        with self.assertRaises(IndexError):
            d.deplacer_page(0, 99)
        with self.assertRaises(IndexError):
            d.pixmap_page(99, 100)


class TestInscriptions(BaseTest):
    def test_insertion_texte(self) -> None:
        d = DocumentPDF()
        d.ouvrir([self.a])
        d.inserer_texte(0, 72, 400, "Bonjour test", 14)
        self.assertIn("Bonjour test", d.doc.load_page(0).get_text())
        with self.assertRaises(ValueError):
            d.inserer_texte(0, 10, 10, "   ")

    def test_insertion_date_du_jour(self) -> None:
        d = DocumentPDF()
        d.ouvrir([self.a])
        d.inserer_date(1, 72, 500)
        attendu = f"Le {datetime.date.today().strftime('%d/%m/%Y')}"
        self.assertIn(attendu, d.doc.load_page(1).get_text())

    def test_insertion_signature(self) -> None:
        d = DocumentPDF()
        d.ouvrir([self.a])
        sig = os.path.join(self.tmp, "sig.png")
        img = Image.new("RGBA", (300, 120), (0, 0, 0, 0))
        ImageDraw.Draw(img).line([(10, 60), (280, 90)], fill=(20, 20, 80, 255),
                                 width=6)
        img.save(sig)
        d.inserer_signature(2, 100, 600, 300, 680, sig)
        self.assertEqual(len(d.doc.load_page(2).get_images()), 1)
        with self.assertRaises(ValueError):
            d.inserer_signature(0, 100, 100, 105, 103, sig)
        with self.assertRaises(FileNotFoundError):
            d.inserer_signature(0, 100, 100, 300, 300, "/inexistant.png")


class TestEnregistrement(BaseTest):
    def test_copie_enregistree_et_original_intact(self) -> None:
        d = DocumentPDF()
        d.ouvrir([self.a])
        d.inserer_texte(0, 72, 400, "Bonjour test", 14)
        original = open(self.a, "rb").read()
        copie = os.path.join(self.tmp, "copie.pdf")
        d.enregistrer_copie(copie)
        self.assertGreater(os.path.getsize(copie), 0)
        self.assertEqual(open(self.a, "rb").read(), original)
        verif = pymupdf.open(copie)
        self.assertEqual(verif.page_count, 3)
        self.assertIn("Bonjour test", verif.load_page(0).get_text())

    def test_refus_d_ecraser_l_original(self) -> None:
        d = DocumentPDF()
        d.ouvrir([self.a])
        with self.assertRaises(ValueError):
            d.enregistrer_copie(self.a)


class TestRenduEtAnnulation(BaseTest):
    def test_pixmap_de_vignette(self) -> None:
        d = DocumentPDF()
        d.ouvrir([self.a])
        pixmap = d.pixmap_page(0, 120)
        self.assertLessEqual(pixmap.width, 120)
        self.assertGreater(pixmap.height, 0)

    def test_limite_d_annulation_a_25(self) -> None:
        d = DocumentPDF()
        d.ouvrir([self.a])
        for i in range(30):
            d.inserer_texte(0, 70, 50 + i, f"ligne {i}")
        compteur = 0
        while d.annuler():
            compteur += 1
        self.assertEqual(compteur, 25)


if __name__ == "__main__":
    unittest.main()
