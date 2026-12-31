"""Creates three made-up client Excel files and a blank answer key. All data is fictional.

Running it again rebuilds the Excel files but never touches an existing answer key.
"""
import csv
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).parent
SAMPLES = ROOT / "samples"
ANSWER_KEY = ROOT / "answer_key_template.csv"


def day(start, offset):
    """The date `offset` days after `start`, or None if either is missing."""
    return None if start is None or offset is None else date.fromisoformat(start) + timedelta(days=offset)


def iso(d):
    return d and d.strftime("%Y-%m-%d")


def day_first(d):
    return d and d.strftime("%d/%m/%Y")


def mixed(d, row):
    """Text such as 'Mar 15, 2024' on even rows, a real Excel date on odd rows."""
    if d is None:
        return None
    return datetime(d.year, d.month, d.day) if row % 2 else d.strftime("%b %d, %Y")


# In the rows below, the plain numbers after the first date are days counted from that date.

A_HEADERS = ["File No.", "Project Name", "Tipo de Acuerdo", "Status", "Date Signed", "Effective Date",
             "Fecha de Vencimiento", "Landowner", "Phone", "Legal Land Description", "Acres", "Monto (CAD)",
             "Physical File Location", "Crew Lead", "Construction Started", "Documents Received",
             "Fecha de Inspección"]
A_ROWS = [
    ("MD-001", "Blue Heron Demo Line", "Lease", "Signed", "2024-03-15", 17, 3669, "Maple Testerson", "403-555-0101", "4-15-33-20-W4", 40, 5200, "Cabinet 3, Drawer B", "Crew Lead 1", 75, 9, -20),
    ("MD-002", "Blue Heron Demo Line", "Easement", "Signed", "2024-04-02", 14, 7319, "Birch Sampleton", "403-555-0102", "NE-22-33-20-W4", 12.5, 3100, "Cabinet 3, Drawer B", "Crew Lead 1", 68, 12, -25),
    ("MD-003", "Blue Heron Demo Line", "Servidumbre", "Signed", "2024-04-19", 12, 7317, "Juniper Mockford", "403-555-0103", "11-27-33-20-W4", 8.75, 2450, "Cabinet 3, Drawer C", "Crew Lead 2", 60, 5, -31),
    ("MD-004", "Paper Lake Pilot", "Option", "Expired", "2023-05-08", 0, 731, "Testa Ficticia", "403-555-0104", "SW-6-41-25-W4", 160, 1500, "Cabinet 4, Drawer A", "Crew Lead 2", None, 15, -12),
    ("MD-005", "Paper Lake Pilot", "Purchase", "Signed", "2024-06-11", 30, None, "Demo Acres Ltd. (fictional)", "403-555-0105", "SE-18-41-25-W4", 158.2, 412000, "Cabinet 4, Drawer A", "Crew Lead 1", 95, 21, -40),
    ("MD-006", "Paper Lake Pilot", "Compra", "Signed", "2024-07-23", 28, None, "Aspen Placeholder", "403-555-0106", "NW-19-41-25-W4", 80, 215500, "Vault 1, Shelf 2", "Crew Lead 3", 88, 18, -33),
    ("MD-007", "Paper Lake Pilot", "Lease", "Signed", "2024-08-05", 27, 3679, "Rowan Exampleby", "403-555-0107", "2-30-41-25-W4", 22, 3900, "Vault 1, Shelf 2", "Crew Lead 3", 70, 7, -18),
    ("MD-008", "Tin Whistle Test Road", "Right of Way", "Signed", "2024-09-12", 19, 9150, "Willow Dummyson", "780-555-0108", "NW-8-45-8-W5", 6.4, 1875, "Cabinet 5, Drawer D", "Crew Lead 2", 230, 11, -27),
    # Deliberate problem: marked Signed, but the signing date is missing (see the blanking step below).
    ("MD-009", "Tin Whistle Test Road", "Derecho de Paso", "Signed", "2024-10-03", 12, 9143, "Cedar Notreal", "780-555-0109", "14-17-45-8-W5", 5.1, 1640, "Cabinet 5, Drawer D", "Crew Lead 2", 209, 16, -22),
    ("MD-010", "Tin Whistle Test Road", "Right of Way", "Cancelled", "2024-10-21", 11, 9142, "Hazel Fakenham", "780-555-0110", "SE-20-45-8-W5", 7.3, 2010, "Offsite Box 12", "Crew Lead 1", None, 24, -30),
    ("MD-011", "Tin Whistle Test Road", "Easement", "Signed", "2025-01-14", 18, 7323, "Sorrel Inventado", "780-555-0111", "9-29-45-8-W5", 9.9, 2700, "Offsite Box 12", "Crew Lead 3", 120, 8, -15),
    ("MD-012", "Blue Heron Demo Line", "Arrendamiento", "Signed", "2025-02-26", 3, 3655, "Alder Pretendo", "403-555-0112", "SW-34-33-20-W4", 35, 4800, "Cabinet 3, Drawer C", "Crew Lead 1", 83, 13, -28),
]


def client_a():
    return [[*r[:4], None if r[0] == "MD-009" else r[4], iso(day(r[4], r[5])), iso(day(r[4], r[6])), *r[7:14],
             *(iso(day(r[4], n)) for n in r[14:])] for r in A_ROWS]


B_HEADERS = ["Nombre del Proyecto", "Código", "Tipo de Contrato", "Status", "Fecha de Firma", "Inicio de Vigencia",
             "Propietario", "Teléfono", "Descripción Legal (LLD)", "Hectáreas", "Pago CAD", "Payment Frequency",
             "Ubicación Física", "Observaciones", "Color de Carpeta", "Inicio de Construcción",
             "Documentos Recibidos", "Sent to Finance"]
B_ROWS = [
    ("Río Inventado Fase 1", "RI-101", "Arrendamiento", "Firmado", "2024-02-05", 24, "Luz Ejemplar", "587-555-0121", "NW-12-52-10-W5", 64.7, 6400, "Anual", "Archivo Central, Caja 12", "Llamar antes de entrar", "Azul", 90, 6, 10),
    ("Río Inventado Fase 1", "RI-102", "Servidumbre", "Firmado", "2024-03-04", 28, "Bruno Muestra", "587-555-0122", "5-13-52-10-W5", 4.2, 2900, "Pago único", "Archivo Central, Caja 12", None, "Azul", 64, 10, 15),
    ("Río Inventado Fase 1", "RI-103", "Servidumbre", "Signed", "2024-04-12", 19, "Clara Supuesta", "587-555-0123", "16-24-52-10-W5", 3.8, 2650, "One-time", "Archivo Central, Caja 13", "Portón cerrado con llave", "Verde", 52, 4, 9),
    ("Río Inventado Fase 1", "RI-104", "Lease", "Firmado", "2024-05-07", 25, "Tomás Delpapel", "587-555-0124", "SE-25-52-10-W5", 32.4, 480, "Mensual", "Archivo Central, Caja 13", None, "Verde", 41, 14, 20),
    ("Colina Imaginaria", "CI-201", "Compra", "Firmado", "2024-06-18", 45, "Inés Quimera", "587-555-0125", "NE-3-57-2-W6", 63.9, 298000, "Pago único", "Bodega Sur, Estante 4", "Venta completa", "Rojo", 130, 20, 26),
    ("Colina Imaginaria", "CI-202", "Opción", "Vencido", "2023-07-10", 5, "Hugo Simulado", "587-555-0126", "SW-10-57-2-W6", 64.1, 1200, "Annual", "Bodega Sur, Estante 4", "No se renovó", "Rojo", None, 11, 17),
    ("Colina Imaginaria", "CI-203", "Compra", "Firmado", "2024-08-09", 38, "Vera Deprueba", "587-555-0127", "NW-11-57-2-W6", 31.7, 154750, "One-time", "Bodega Sur, Estante 5", None, "Rojo", 101, 12, 19),
    ("Colina Imaginaria", "CI-204", "Opción", "Borrador", None, None, "Óscar Ficticio", "587-555-0128", "SE-14-57-2-W6", 64.6, 1350, "Anual", "Bodega Sur, Estante 5", "Pendiente de firma", "Amarillo", None, None, None),
    ("Sendero de Prueba", "SP-301", "Derecho de Paso", "Firmado", "2024-09-03", 28, "Nora Noexiste", "587-555-0129", "7-32-60-15-W5", 2.6, 1980, "Pago único", "Archivo Central, Caja 20", "Cruza un arroyo", "Azul", 240, 7, 13),
    ("Sendero de Prueba", "SP-302", "Right of Way", "Firmado", "2024-10-08", 24, "Iván Demostrado", "587-555-0130", "10-33-60-15-W5", 2.9, 2100, "Pago único", "Archivo Central, Caja 20", None, "Azul", 205, 9, 14),
    ("Sendero de Prueba", "SP-303", "Derecho de Paso", "Cancelado", "2024-11-06", 25, "Elena Imaginada", "587-555-0131", "NE-34-60-15-W5", 3.1, 2250, "Pago único", "Archivo Central, Caja 21", "Cambio de ruta", "Amarillo", None, 5, 12),
    ("Sendero de Prueba", "SP-304", "Servidumbre", "Firmado", "2025-01-09", 23, "Pablo Plantilla", "587-555-0132", "1-35-60-15-W5", 3.4, 2375, "Pago único", "Archivo Central, Caja 21", "Ganado en el terreno", "Verde", 112, 17, 25),
]


def client_b():
    return [[*r[:4], day_first(day(r[4], 0)), day_first(day(r[4], r[5])), *r[6:15],
             *(day_first(day(r[4], n)) for n in r[15:])] for r in B_ROWS]


C_TITLE = "NORTE DEMO - LAND LIST / LISTA DE TERRENOS (sample data, not real)"
C_HEADERS = ["Ref #", "PROYECTO", "Agmt Type", "Estado", "Signed / Firmado", "Vence", "Owner Name",
             "LSD/Qtr-Sec-Twp-Rge-Mer", "Area (ac)", "Valor $", "Doc Storage / Archivo", "Comments / Notas",
             "Truck Access Y/N", "Survey Done / Topografía", "Docs Rec'd", "Aviso al Propietario"]
C_ROWS = [
    ("N-1", "Moose Mirage", "Lease", "Signed", "2024-01-22", 3653, "Sunny Madeup", "NE-5-72-6-W6", 50, 5750, "Box 7 - Bodega Norte", "gravel road", "Y", -14, 6, -45),
    ("N-2", "Moose Mirage", "Arrendamiento", "Firmado", "2024-02-13", 3653, "Marcos Irreal", "SE-8-72-6-W6", 48.5, 5600, "Box 7 - Bodega Norte", None, "Y", -10, 13, -50),
    ("N-3", "Moose Mirage", "Easement", "Signed", "2024-03-28", 7305, "Olive Nobody", "12-9-72-6-W6", 10.2, 2800, "Box 8 - Bodega Norte", "perro en la casa", "N", -21, 8, -38),
    ("N-4", "Moose Mirage", "Servidumbre", "Signed", "2024-05-16", 7305, "Paloma Falsa", "3-16-72-6-W6", 11, 2950, "Box 8 - Bodega Norte", None, "Y", -9, 19, -42),
    ("N-5", "Cloudberry Mock Site", "Purchase", "Signed", "2024-06-03", None, "Clover Unreal", "NW-21-65-22-W5", 159, 387000, "Filing room 2 / Sala 2", "includes old barn", "Y", -30, 22, -60),
    # Deliberate problem: badly written land description (one part is missing).
    ("N-6", "Cloudberry Mock Site", "Compra", "Firmado", "2024-07-17", None, "Rita Sinnombre", "NW 8-45 W5", 77.8, 189900, "Filing room 2 / Sala 2", "revisar ubicación", "Y", -25, 10, -55),
    ("N-7", "Cloudberry Mock Site", "Option", "Expired", "2023-08-29", 731, "Basil Nonesuch", "SW-28-65-22-W5", 160, 1400, "Filing room 2 / Sala 2", None, "N", -7, 14, -33),
    ("N-8", "Cloudberry Mock Site", "Opción", "Cancelado", "2024-09-24", 730, "Dario Dibujado", "SE-33-65-22-W5", 155.5, 1450, "Box 11 - Bodega Norte", "owner changed mind", "N", -12, 9, -36),
    ("N-9", "Papel Crossing", "ROW", "Signed", "2024-10-10", 9131, "Fern Imaginary", "6-2-80-12-W6", 4.8, 1725, "Box 11 - Bodega Norte", None, "Y", -18, 5, -40),
    ("N-10", "Papel Crossing", "Derecho de Paso", "Firmado", "2024-11-19", 9131, "Gloria Garabato", "13-3-80-12-W6", 5.5, 1890, "Box 12 - Bodega Norte", "cerca nueva", "Y", -16, 15, -47),
    ("N-11", "Papel Crossing", "ROW", "Signed", "2025-02-07", 9131, "Reed Hypothetical", "NE-10-80-12-W6", 6.1, 2040, "Box 12 - Bodega Norte", "wet in spring", "N", -23, 12, -52),
    ("N-12", "Papel Crossing", "Easement", "Signed", "2025-03-11", 7305, "Selma Sinreal", "15-11-80-12-W6", 7.7, 2325, "Box 12 - Bodega Norte", None, "Y", -11, 7, -35),
]


def client_c():
    rows = [[*r[:4], mixed(day(r[4], 0), i), mixed(day(r[4], r[5]), i), *r[6:13],
             *(mixed(day(r[4], n), i) for n in r[13:])] for i, r in enumerate(C_ROWS)]
    rows.insert(5, list(rows[3]))  # Deliberate problem: N-4 appears twice.
    return rows


# file name -> (title above the headers, headers, rows)
FILES = {
    "client_a_maple_demo.xlsx": (None, A_HEADERS, client_a()),
    "client_b_rio_demo.xlsx": (None, B_HEADERS, client_b()),
    "client_c_norte_demo.xlsx": (C_TITLE, C_HEADERS, client_c()),
}


def write_excel(path, title, headers, rows):
    wb = Workbook()
    ws = wb.active
    if title:
        ws.append([title])
    ws.append(headers)
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True)
        ws.column_dimensions[get_column_letter(cell.column)].width = max(16, len(cell.value) + 2)
    for row in rows:
        ws.append(row)
    for cells in ws.iter_rows():
        for cell in cells:
            if cell.is_date:
                cell.number_format = "yyyy-mm-dd"
    wb.save(path)


def read_excel(name):
    """Headers and rows as they really are in the saved file."""
    rows = list(load_workbook(SAMPLES / name).active.iter_rows(values_only=True))
    if FILES[name][0]:
        rows = rows[1:]
    return list(rows[0]), rows[1:]


def valid_land(text):
    m = re.fullmatch(r"(NE|NW|SE|SW|\d{1,2})-(\d{1,2})-(\d{1,3})-(\d{1,2})-W([456])", text)
    if not m:
        return False
    part, section, township, range_, _ = m.groups()
    return ((not part.isdigit() or 1 <= int(part) <= 16) and 1 <= int(section) <= 36
            and 1 <= int(township) <= 126 and 1 <= int(range_) <= 30)


def check():
    fields = [f["name"] for f in json.loads((ROOT / "schema.json").read_text(encoding="utf-8"))["fields"]]
    exposed = json.loads((ROOT / "exposed_fields.json").read_text(encoding="utf-8"))["reportable"]
    assert len(fields) == 15 and list(exposed) == fields and sum(exposed.values()) == 10

    data = {name: read_excel(name) for name in FILES}
    a, b, c = (rows for _, rows in data.values())
    assert [len(a), len(b), len(c)] == [12, 12, 13]
    # The fifth column of every file is a date: one gap in A, day-first text in B, text and real dates in C.
    assert sum(r[4] is None for r in a) == 1
    assert all(re.fullmatch(r"\d\d/\d\d/\d{4}", r[4]) for r in b if r[4])
    assert {type(r[4]) for r in c} == {str, datetime}
    assert len(set(c)) == 12
    lands = [v for rows in (a, b, c) for r in rows for v in r if isinstance(v, str) and re.search(r"\d[ -]W[456]$", v)]
    assert len(lands) == 37 and [v for v in lands if not valid_land(v)] == ["NW 8-45 W5"]


def write_answer_key():
    if ANSWER_KEY.exists():
        print("Answer key already exists, left alone:", ANSWER_KEY.name)
        return
    # utf-8-sig so Excel shows the accents correctly
    with ANSWER_KEY.open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)
        out.writerow(["source_file", "column_name", "bucket", "target_field"])
        for name in FILES:
            out.writerows([name, header, "", ""] for header in read_excel(name)[0])
    print("Created", ANSWER_KEY.name)


if __name__ == "__main__":
    SAMPLES.mkdir(exist_ok=True)
    for name, (title, headers, rows) in FILES.items():
        assert all(len(r) == len(headers) for r in rows), name
        write_excel(SAMPLES / name, title, headers, rows)
        print(f"Created samples/{name}: {len(rows)} rows, {len(headers)} columns")
    check()
    write_answer_key()
    print("All checks passed")
