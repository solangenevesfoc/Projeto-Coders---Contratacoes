import csv
import math
import mimetypes
from datetime import datetime, date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
CSV_PATH = ROOT_DIR / "dados" / "contratacoes.csv"
DATA_DIR = ROOT_DIR / "dados"
ASSETS_DIR = ROOT_DIR / "assets"
HOST = "127.0.0.1"
PORT = 8000
DATE_FIELDS = ["Datacontratacao", "Datacontrato", "Posição"]


def parse_value(value):
    if value is None:
        return 0.0
    value = value.strip().replace(".", "").replace(",", ".")
    try:
        return float(value)
    except ValueError:
        return 0.0


def parse_date(value):
    if not value:
        return None
    value = value.strip()
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def load_contracts():
    contracts = []
    with CSV_PATH.open("r", encoding="utf-8", newline="") as csvfile:
        reader = csv.DictReader(csvfile, delimiter=";")
        if reader.fieldnames and reader.fieldnames[0].startswith("\ufeff"):
            reader.fieldnames[0] = reader.fieldnames[0].lstrip("\ufeff")
        for row in reader:
            if not any(row.values()):
                continue
            row = {key.lstrip("\ufeff"): value for key, value in row.items()}
            for name in DATE_FIELDS:
                if name in row and row[name].strip():
                    row["Datacontrato"] = row[name].strip()
                    break
            row["ValordasContratações"] = parse_value(row.get("ValordasContratações", "0"))
            row["_DatacontratoDate"] = parse_date(row.get("Datacontrato", ""))
            contracts.append(row)
    return contracts


def format_currency(value):
    return f"R$ {value:,.2f}".replace(",", "#").replace(".", ",").replace("#", ".")


def month_label(year_month_date):
    return year_month_date.strftime("%m/%Y")


def build_bar_chart(months, values):
    if not months:
        return "<p>Nenhum dado mensal disponível.</p>"

    width = 820
    height = 340
    margin_left = 70
    margin_bottom = 60
    chart_width = width - margin_left - 40
    chart_height = height - 80
    max_value = max(values) if values else 0.0
    bar_count = len(months)
    bar_width = chart_width / bar_count * 0.7
    gap = chart_width / bar_count * 0.3

    svg = [f"<svg width=\"{width}\" height=\"{height}\" viewBox=\"0 0 {width} {height}\">"]
    svg.append(f"<rect x=\"{margin_left - 10}\" y=\"15\" width=\"{chart_width + 20}\" height=\"{chart_height + 30}\" fill=\"#fff9f1\" stroke=\"rgba(190,74,71,0.35)\" stroke-width=\"1\" />")
    svg.append(f"<line x1=\"{margin_left}\" y1=\"{height - margin_bottom}\" x2=\"{width - 20}\" y2=\"{height - margin_bottom}\" stroke=\"rgba(1,138,128,0.8)\" stroke-width=\"1\" />")

    for idx, value in enumerate(values):
        x = margin_left + idx * (bar_width + gap)
        bar_height = 0 if max_value == 0 else (value / max_value) * (chart_height - 20)
        y = height - margin_bottom - bar_height
        bar_color = ["rgb(190,74,71)", "rgb(246,139,31)", "rgb(1,138,128)"][idx % 3]
        svg.append(f"<rect x=\"{x:.1f}\" y=\"{y:.1f}\" width=\"{bar_width:.1f}\" height=\"{bar_height:.1f}\" fill=\"{bar_color}\" rx=\"4\" />")
        svg.append(f"<text x=\"{x + bar_width / 2:.1f}\" y=\"{y - 8:.1f}\" font-size=\"12\" text-anchor=\"middle\" fill=\"{bar_color}\">{format_currency(value)}</text>")
        svg.append(f"<text x=\"{x + bar_width / 2:.1f}\" y=\"{height - margin_bottom + 20}\" font-size=\"12\" text-anchor=\"middle\" fill=\"rgb(1,138,128)\">{months[idx]}</text>")

    svg.append("</svg>")
    return "\n".join(svg)


def build_html(contracts):
    latest_date = max((c.get("_DatacontratoDate") for c in contracts if c.get("_DatacontratoDate") is not None), default=None)
    contracts_today = [c for c in contracts if c.get("_DatacontratoDate") == latest_date] if latest_date else []

    agency_summary = {}
    for contract in contracts:
        agency = contract.get("Agência", "-").strip()
        summary = agency_summary.setdefault(agency, {"count": 0, "total": 0.0})
        summary["count"] += 1
        summary["total"] += contract["ValordasContratações"]

    agencies = sorted(agency_summary.items(), key=lambda item: item[0].upper())
    contracts_by_client = sorted(contracts, key=lambda c: c.get("NomeCliente", "").upper())

    month_summary = {}
    for contract in contracts:
        dt = contract.get("_DatacontratoDate")
        if dt is None:
            continue
        month_start = dt.replace(day=1)
        month_summary.setdefault(month_start, 0.0)
        month_summary[month_start] += contract["ValordasContratações"]

    months_sorted = sorted(month_summary.items())
    month_labels = [month_label(month) for month, _ in months_sorted]
    month_values = [total for _, total in months_sorted]
    chart_svg = build_bar_chart(month_labels, month_values)

    html = [
        "<!DOCTYPE html>",
        "<html lang=\"pt-BR\">",
        "<head>",
        "<meta charset=\"UTF-8\">",
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">",
        "<title>Contratações</title>",
        "<style>",
        "body{font-family:Arial,sans-serif;margin:0;padding:0;background:#fff6e8;color:#222}",
        "main{max-width:1100px;margin:0 auto;padding:24px}",
        "h1,h2{color:rgb(190,74,71)}",
        "table{width:100%;border-collapse:collapse;margin:16px 0}",
        "th,td{padding:10px;border:1px solid rgba(190,74,71,0.35);text-align:left;font-size:0.95rem}",
        "th{background:rgb(190,74,71);color:#fff}",
        "tr:nth-child(even){background:rgba(246,139,31,0.12)}",
        "section{margin-bottom:40px}",
        ".report-header{display:flex;align-items:center;gap:16px;margin-bottom:24px;flex-wrap:wrap}",
        ".report-header img{width:88px;height:auto;border-radius:12px;background:#fff;padding:8px;border:1px solid rgba(190,74,71,0.25)}",
        ".report-header-content{min-width:220px}",
        ".report-header-content p{margin:8px 0 0;font-size:1rem;color:#444}",
        ".chart-card{background:#fff9f4;padding:18px;border:1px solid rgba(246,139,31,0.25);border-radius:12px;box-shadow:0 2px 8px rgba(190,74,71,0.08);box-sizing:border-box}",
        ".chart-card svg{width:100%;height:auto;display:block;max-width:100%}",
        ".chart-label{font-size:0.95rem;color:rgb(1,138,128);font-weight:700}",
        "@media (max-width: 520px){.chart-card{padding:12px}}",
        "</style>",
        "</head>",
        "<body>",
        "<main>",
        "<div class=\"report-header\">",
        "<img src=\"/assets/robozinho.png\" alt=\"Robozinho\">",
        "<div class=\"report-header-content\">",
        "<h1>Relatório de Contratações</h1>",
        f"<p>Posição: <strong>{latest_date.strftime('%d/%m/%Y') if latest_date else 'N/A'}</strong></p>",
        "</div>",
        "</div>",
        "<section>",
        "<h2>Contratações da data mais atual</h2>",
    ]
    if contracts_today:
        html.append("<table>")
        html.append("<thead><tr><th>Data</th><th>Agência</th><th>Fonte</th><th>Cliente</th><th>Qtd</th><th>Valor</th></tr></thead>")
        html.append("<tbody>")
        for contract in contracts_today:
            html.append(
                "<tr>"
                f"<td>{contract.get('Datacontrato','')}</td>"
                f"<td>{contract.get('Agência','')}</td>"
                f"<td>{contract.get('FontedeRecurso','')}</td>"
                f"<td>{contract.get('NomeCliente','')}</td>"
                f"<td>{contract.get('QuantidadedeContratações','')}</td>"
                f"<td>{format_currency(contract['ValordasContratações'])}</td>"
                "</tr>"
            )
        html.append("</tbody>")
        html.append("</table>")
    else:
        if latest_date:
            html.append(f"<p>Nenhuma contratação encontrada para {latest_date.strftime('%d/%m/%Y')} com base na coluna Datacontrato.</p>")
        else:
            html.append("<p>Nenhuma data válida encontrada nos contratos.</p>")

    html.extend([
        "</section>",
        "<section>",
        "<h2>Evolução Mensal</h2>",
        "<div class=\"chart-card\">",
        chart_svg,
        "</div>",
        "</section>",
        "<section>",
        "<h2>Contratações por Agência</h2>",
        "<table>",
        "<thead><tr><th>Agência</th><th>Quantidade</th><th>Valor Total</th></tr></thead>",
        "<tbody>",
    ])

    for agency, summary in agencies:
        html.append(
            "<tr>"
            f"<td>{agency}</td>"
            f"<td>{summary['count']}</td>"
            f"<td>{format_currency(summary['total'])}</td>"
            "</tr>"
        )

    html.extend([
        "</tbody>",
        "</table>",
        "</section>",
        "<section>",
        "<h2>Contratações por Cliente (ordem alfabética)</h2>",
        "<table>",
        "<thead><tr><th>Cliente</th><th>Agência</th><th>Data</th><th>Valor</th></tr></thead>",
        "<tbody>",
    ])

    for contract in contracts_by_client:
        html.append(
            "<tr>"
            f"<td>{contract.get('NomeCliente','')}</td>"
            f"<td>{contract.get('Agência','')}</td>"
            f"<td>{contract.get('Datacontrato','')}</td>"
            f"<td>{format_currency(contract['ValordasContratações'])}</td>"
            "</tr>"
        )

    html.extend([
        "</tbody>",
        "</table>",
        "</section>",
        "</main>",
        "</body>",
        "</html>",
    ])

    return "\n".join(html)


class ContractHTTPRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/dados/") or self.path.startswith("/assets/"):
            if self.path.startswith("/dados/"):
                file_path = DATA_DIR / self.path.removeprefix("/dados/")
                allowed_dir = DATA_DIR.resolve()
            else:
                file_path = ASSETS_DIR / self.path.removeprefix("/assets/")
                allowed_dir = ASSETS_DIR.resolve()
            try:
                file_path = file_path.resolve()
            except Exception:
                self.send_error(404, "Arquivo não encontrado")
                return
            if not str(file_path).startswith(str(allowed_dir)) or not file_path.exists():
                self.send_error(404, "Arquivo não encontrado")
                return

            content_type, _ = mimetypes.guess_type(str(file_path))
            content_type = content_type or "application/octet-stream"
            with file_path.open("rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if self.path != "/":
            self.send_error(404, "Página não encontrada")
            return

        contracts = load_contracts()
        html = build_html(contracts)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html.encode("utf-8"))))
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def log_message(self, format, *args):
        return


def run_server():
    server_address = (HOST, PORT)
    httpd = HTTPServer(server_address, ContractHTTPRequestHandler)
    print(f"Servidor rodando em http://{HOST}:{PORT} ")
    print("Pressione Ctrl+C para parar.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor interrompido.")
        httpd.server_close()


if __name__ == "__main__":
    run_server()
