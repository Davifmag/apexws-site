import os
import datetime
import requests

RESEND_API_KEY = os.getenv("RESEND_API_KEY")
RESEND_FROM = os.getenv("RESEND_FROM", "ApexWS <contato@apexws.com.br>")
DESTINO = os.getenv("CONTATO_DESTINO", "contato@apexws.com.br")
SISTEMA_API_URL = os.getenv("SISTEMA_API_URL", "").rstrip("/")
SISTEMA_API_KEY = os.getenv("SISTEMA_API_KEY", "")

def buscar_pendencias_do_dia():
    """Se SISTEMA_API_URL estiver configurado, busca compromissos/contratos do dia."""
    if not SISTEMA_API_URL:
        return {"agendas": [], "contratos": []}
    headers = {"X-API-Key": SISTEMA_API_KEY} if SISTEMA_API_KEY else {}
    try:
        resp = requests.get(f"{SISTEMA_API_URL}/api/pendendias-hoje", headers=headers, timeout=15)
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
        f"<li><strong>{a.get('hora','--:--')}</strong> - {a.get('título', 'Compromisso')} ({a.get('cliente','')})</li>"
        for a in agendas
    ) or "<li>Nenhuma agenda para hoje.</li>"

    linhas_contratos = "".join(
        f"<li><strong>{c.get('cliente','Cliente')}</strong> - vence em {c.get('vencimento','')}</li>"

        for c in contratos
    ) or "<li>Nenhum contrato a vencer.</li>"

    payload = {
        "from": RESEND_FROM,
        "to": [DESTINO],
        "subject": f"[ApexWS] Resumo diário - {hoje}",
        "html": f"""
            <h2>Resumo do dia — {hoje}</h2>
            <h3>Agendas</h3>
            <ul>{linhas_agendas}</ul>
            <h3>Contratos</h3>
            <ul>{linhas_contratos}</ul>
""",
    }

    resp = requests.post(
        "https://api.resend.com/emails",
        headers={"Authorization": f"Bearer {RESEND_API_KEY}", "Content-Type": "application/json"},
        json=payload,
        timeout=15,
    )
    if resp.status_code not in (200, 201):
        print(f"Erro Resend: {resp.status_code} - {resp.text}")
    else:
        print("Resumo diário enviado com sucesso.")

# Exemplo: envia lembrete para um webhook/Telegram/WhatsApp
def main():
    webhook = os.getenv("ALERTA_WEBHOOK")
    if not webhook:
        print("ALERTA_WEBHOOK não configurado.")
        return
    requests.post(webhook, json={"texto": "Verificar contratos e agendas do dia"}, timeout=15)
    print("Lembrete enviado.")

if __name__ == "__main__":
    main()