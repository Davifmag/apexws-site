import datetime
import html
import os
import requests

RESEND_API_KEY = os.getenv("RESEND_API_KEY")
RESEND_FROM = os.getenv("RESEND_FROM", "ApexWS <contato@apexws.com.br>")
DESTINO = os.getenv("CONTATO_DESTINO", "contato@apexws.com.br")
SISTEMA_API_URL = os.getenv("SISTEMA_API_URL", "").rstrip("/")
SISTEMA_API_KEY = os.getenv("SISTEMA_API_KEY", "")


def buscar_pendencias_do_dia():
    if not SISTEMA_API_URL:
        return {"agendas": [], "contratos": []}

    headers = {"X-Api-Key": SISTEMA_API_KEY} if SISTEMA_API_KEY else {}
    try:
        resp = requests.get(
            f"{SISTEMA_API_URL}/api/pendencias-hoje",
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        print(f"[aviso] Não foi possível consultar o sistema: {exc}")
        return {"agendas": [], "contratos": []}

def enviar_email_resumo(dados):
    if not RESEND_API_KEY:
        print("RESEND_API_KEY não configurada.")
        return
    
    hoje = datetime.date.today().strftime("%d/%m/%Y")
    agendas = dados.get("agendas") or []
    contratos = dados.get("contratos") or []

    linhas_agendas = "".join(
        f"<li><strong>{html.escape(str(a.get('hora','--:--')))}</strong> - "
        f"{html.escape(str(a.get('titulo','Compromisso')))} "
        f"({html.escape(str(a.get('cliente','')))})</li>"
        for a in agendas
    ) or "<li>Nenhuma agenda para hoje.</li>"

    linhas_contratos = "".join(
        f"<li><strong>{html.escape(str(c.get('cliente','Cliente')))}</strong> - "
        f"vence em {html.escape(str(c.get('vencimento','')))}</li>"
        for c in contratos
    ) or "<li>Nenhum contrato a vencer.</li>"

    payload = {
        "from": RESEND_FROM,
        "to": [DESTINO],
        "subject": f"[ApexWS] Resumo diário - {hoje}",
        "html": (
            f"<h2>Resumo do dia - {hoje}</h2>"
            f"<h3>Agendas</h3><ul>{linhas_agendas}</ul>"
            f"<h3>Contratos</h3><ul>{linhas_contratos}</ul>"
        ),
    }

    resp = requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {RESEND_API_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=15,
    )
    if resp.status_code not in (200, 201):
        print(f"Erro Resend: {resp.status_code} - {resp.text}")
    else:
        print("Resumo diário enviado com sucesso.")

def main():
    dados = buscar_pendencias_do_dia()
    enviar_email_resumo(dados)


if __name__ == "__main__":
    main()