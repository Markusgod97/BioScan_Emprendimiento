"""Genera un único .docx con toda la documentación de `docs/` (documentación como código → entregable en Word).

Uso (desde la raíz del proyecto):   python tools/generar_documentacion_docx.py [salida.docx]

Requiere `pandoc` y, para los diagramas Mermaid, `mmdc` (@mermaid-js/mermaid-cli). Si falta `mmdc`, los diagramas
Mermaid se dejan como bloque de código y se avisa.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
VERSION = re.search(r'__version__\s*=\s*"([^"]+)"', (RAIZ / "bioscan" / "__init__.py").read_text(encoding="utf-8")).group(1)
SALIDA = Path(sys.argv[1]) if len(sys.argv) > 1 else DOCS / f"BioScan_Documentacion_v{VERSION}.docx"

ORDEN = ["README.md", "01_ERS_requisitos.md", "02_arquitectura_y_diseno.md", "03_referencia_api.md", "04_plan_de_pruebas.md",
         "05_manual_de_usuario.md", "06_despliegue_y_operacion.md", "07_seguridad_y_privacidad.md", "08_gestion_del_proyecto.md",
         "09_guia_de_sustentacion.md", "adr/README.md", *sorted(p.name and f"adr/{p.name}" for p in (DOCS / "adr").glob("ADR-*.md"))]
ENLACE_LOCAL = re.compile(r"(?<!!)\[([^\]]+)\]\((?!https?://|#|mailto:)[^)]*\)")     # enlaces a otros .md: se deja el texto
BLOQUE_MERMAID = re.compile(r"```mermaid\n(.*?)```", re.S)


def render_mermaid(codigo: str, destino: Path) -> bool:
    mmdc = shutil.which("mmdc")
    if not mmdc:
        return False
    fuente = destino.with_suffix(".mmd")
    fuente.write_text(codigo, encoding="utf-8")
    r = subprocess.run([mmdc, "-i", str(fuente), "-o", str(destino), "-b", "white", "-s", "2"], capture_output=True, text=True)
    return r.returncode == 0 and destino.exists()


def dar_formato(ruta: Path) -> None:
    """Ajusta el .docx generado por pandoc: márgenes, tablas a todo el ancho con bordes y encabezado, imágenes que caben en la página."""
    try:
        from docx import Document
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Cm, Pt
    except ImportError:
        print("Aviso: instala python-docx para mejorar el formato de tablas e imágenes.", file=sys.stderr)
        return
    doc = Document(str(ruta))
    for sec in doc.sections:
        sec.page_width, sec.page_height = Cm(21.59), Cm(27.94)       # Carta
        sec.left_margin = sec.right_margin = Cm(2)
        sec.top_margin = sec.bottom_margin = Cm(2)
    ancho_util = doc.sections[0].page_width - doc.sections[0].left_margin - doc.sections[0].right_margin
    alto_util = doc.sections[0].page_height - doc.sections[0].top_margin - doc.sections[0].bottom_margin - Cm(1.5)

    for t in doc.tables:
        tbl = t._tbl
        pr = tbl.tblPr
        for tag in ("w:tblW", "w:tblLayout", "w:tblBorders"):
            for e in pr.findall(qn(tag)):
                pr.remove(e)
        w = OxmlElement("w:tblW"); w.set(qn("w:type"), "pct"); w.set(qn("w:w"), "5000"); pr.append(w)
        lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "autofit"); pr.append(lay)
        b = OxmlElement("w:tblBorders")
        for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{lado}")
            e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:color"), "B7C0CC"); b.append(e)
        pr.append(b)
        grid = tbl.find(qn("w:tblGrid"))
        if grid is not None:                       # sin anchos fijos: Word reparte según el contenido
            for g in grid.findall(qn("w:gridCol")):
                g.attrib.pop(qn("w:w"), None)
        for i, fila in enumerate(t.rows):
            for celda in fila.cells:
                for par in celda.paragraphs:
                    for r in par.runs:
                        r.font.size = Pt(8.5)
                        if i == 0:
                            r.font.bold = True
                if i == 0:
                    tcpr = celda._tc.get_or_add_tcPr()
                    sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), "E3EAF6"); tcpr.append(sh)

    for forma in doc.inline_shapes:
        if forma.width > ancho_util or forma.height > alto_util:
            f = min(ancho_util / forma.width, alto_util / forma.height)
            forma.width, forma.height = int(forma.width * f), int(forma.height * f)
    doc.save(str(ruta))


def main() -> int:
    if not shutil.which("pandoc"):
        print("Falta pandoc (https://pandoc.org).", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        partes, n_diag, sin_render = [], 0, 0
        for nombre in ORDEN:
            ruta = DOCS / nombre
            if not ruta.exists():
                continue
            texto = ruta.read_text(encoding="utf-8")
            texto = ENLACE_LOCAL.sub(r"\1", texto)

            def reemplazar(m):
                nonlocal n_diag, sin_render
                n_diag += 1
                png = tmp / f"diagrama_{n_diag:02d}.png"
                if render_mermaid(m.group(1), png):
                    return f"![Diagrama {n_diag}]({png})"
                sin_render += 1
                return m.group(0)

            texto = BLOQUE_MERMAID.sub(reemplazar, texto)
            # las imágenes relativas (capturas/..., diagramas/...) se resuelven contra docs/
            if nombre.startswith("adr/"):
                texto = texto.replace("](../", "](")
            partes.append(texto.strip() + "\n")
        unido = tmp / "documentacion.md"
        unido.write_text("\n".join(partes), encoding="utf-8")
        meta = tmp / "meta.yaml"
        meta.write_text(
            f'---\ntitle: "BioScan — Documentación del proyecto"\nsubtitle: "Plataforma web con visión por computador para caracterizar nanopartículas · versión {VERSION}"\n'
            'author: "Marcos Jesús López Jaimes · Ingeniería de Software · Corporación Universitaria Iberoamericana"\n'
            'lang: es-CO\n---\n', encoding="utf-8")
        # salto de página antes de cada título de nivel 1 (cada documento empieza en página nueva), salvo el primero
        filtro = tmp / "salto.lua"
        filtro.write_text(
            'local primero = true\n'
            'function Header(h)\n'
            '  if h.level == 1 then\n'
            '    if primero then primero = false; return h end\n'
            '    return {pandoc.RawBlock("openxml", \'<w:p><w:r><w:br w:type="page"/></w:r></w:p>\'), h}\n'
            '  end\n'
            'end\n', encoding="utf-8")
        SALIDA.parent.mkdir(parents=True, exist_ok=True)
        cmd = ["pandoc", str(meta), str(unido), "-f", "gfm+yaml_metadata_block", "-o", str(SALIDA), "--toc", "--toc-depth=2",
               f"--resource-path={DOCS}", f"--lua-filter={filtro}"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            print(r.stderr, file=sys.stderr)
            return r.returncode
    dar_formato(SALIDA)
    print(f"Generado: {SALIDA}  ({n_diag} diagramas Mermaid, {sin_render} sin convertir)")
    if sin_render:
        print("Aviso: instala @mermaid-js/mermaid-cli (mmdc) para convertir todos los diagramas.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
