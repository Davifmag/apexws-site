import datetime
import html
import os
import time
from collections import defaultdict, deque
from functools import wraps

import requests
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__, static_folder="public", static_url_path="")

# ===== Configurações de proteção do formulário =====
TENTATIVAS_POR_IP = defaultdict(deque)
JANELA_SEGUNDOS = 600   # 10 minutos
MAX_ENVIOS = 3          # máximo de envios por IP na janela
TEMPO_MINIMO_FORM = 2   # segundos mínimos entre abrir o form e enviar

# ===== Helpers =====
def ip_do_cliente():
    fowarded = request.headers.get("X-Fowarded-For", "")
    if fowarded:
        return fowarded.split(",")[0].strip()
    return request.remote_addr or "desconhecido"

def rate_limit_excedido(ip):
    agora = time.time()
    fila = TENTATIVAS_POR_IP[ip]
    while fila and agora - fila[0] > JANELA_SEGUNDOS:
        fila.popleft()
    if len(fila) >= MAX_ENVIOS:
        return True
    fila.append(agora)
    return False

def requer_api_key(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        esperada = os.getenv("INTERNAL_API_KEY", "")
        recebida = request.headers.get("X-Api-Key", "")
        if not esperada or recebida != esperada:
            return jsonify({"ok": False, "erro": "Não autorizado."}), 401
        return f(*args, **kwargs)
    return wrapper

def enviar_email_resend(para, assunto, html_conteudo, reply_to=None):
    api_key = os.getenv("RESEND_API_KEY")
    remetente = os.getenv(
        "RESEND_FROM",
        "ApexWS <contato@apexws.com.br>"
    )
    if not api_key:
        raise RuntimeError("RESEND_API_KEY não configurada.")

    payload = {
        "from": remetente,
        "to": [para] if isinstance(para, str) else para,
        "subject": assunto,
        "html": html_conteudo,
    }
    if reply_to:
        payload["reply_to"] = reply_to

    resp = requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=15,
    )
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Resend {resp.status_code}: {resp.text}")
    return resp.json()


# ===== Rotas do site =====
@app.route("/")
def home():
    return send_from_directory("public", "index.html")


@app.errorhandler(404)
def pagina_nao_encontrada(_e):
    return send_from_directory("public", "404.html"), 404

# ===== Töpico 1: Contato com honeypot + timestamp + ratelimit =====
@app.route("/api/contato", methods=["POST"])
def api_contato():
    ip = ip_do_cliente()

    if rate_limit_excedido(ip):
        return jsonify({
            "ok": False,
            "erro": "Muitas tentativas. Aguarde alguns minutos e tente novamente."
        }), 429
    
    data = request.get_json(silent=True) or {}

    # 1) Honeypot: bots preenchem campos invisíveis
    if (data.get("website") or "").strip():
        app.logger.warning("Spam bloqueado por honeypot | IP=%s", ip)
        return jsonify({
            "ok": True,
            "mensagem": "Recebido."
        }), 200
    
    # 2) Timestamp mínimo
    try:
        ts = int(data.get("ts") or 0)
    except (TypeError, ValueError):
        ts = 0

    if ts <= 0:
        return jsonify({
            "ok": False,
            "erro": "Sessão expirada. Recarregue a página e tente novamente."
        }), 400
    
    if (time.time() - ts) < TEMPO_MINIMO_FORM:
        app.logger.warning("Spam bloqueado por tempo mínimo | IP=%s", ip)
        return jsonify({
            "ok": False,
            "erro": "Envio muito rápido. Aguarde um instante e tente novamente."
        }), 400
    
    nome = (data.get("nome") or "").strip()[:120]
    contato = (data.get("contato") or "").strip()[:160]
    assunto = (data.get("assunto") or "").strip()[:160]
    mensagem = (data.get("mensagem") or "").strip()[:4000]

    if not nome or not contato or not mensagem:
        return jsonify({
            "ok": False,
            "erro": "Preencha nome, contato e mensagem."
        }), 400
    
    destino = os.getenv("CONTATO_DESTINO", "ApexWS <contato@apexws.com.br>")

    # Escapa HTML para evitar injeção no corpo do e-Mail
    nome_safe = html.escape(nome)
    contato_safe = html.escape(contato)
    assunto_safe = html.escape(assunto or "Novo contato pelo site")
    mensagem_safe = html.escape(mensagem).replace("\n", "<br>")

    corpo_html = f"""
        <h2>Novo contato pelo site ApexWS</h2>
        <p><strong>Nome:</strong> {nome_safe}</p>
        <p><strong>Contato:</strong> {contato_safe}</p>
        <p><strong>Assunto:</strong> {assunto_safe}</p>
        <p><strong>Mensagem:</strong></p>
        <p>{mensagem_safe}</p>
    """

    try:
        enviar_email_resend(
            destino,
            f"[ApexWS] {assunto_safe}",
            corpo_html,
            reply_to=contato if "@" in contato else None,
        )
    except Exception as exc:
        app.logger.error("Erro ao enviar contato via Resend: %s", exc)
        return jsonify({
            "ok": False,
            "erro": f"Falha ao enviar mensagem: {exc}"
        }), 502
    
    return jsonify({
        "ok": True,
        "mensagem": "Mensagem enviada com sucesso!"
    })


# ===== Tópico 2: Rotas internas para o sistema de agendas/contratos =====
@app.route("/api/notificacoes/agendamento", methods=["POST"])
@requer_api_key
def notificar_agendamento():
    data = request.get_json(silent=True) or {}
    para = (data.get("email") or "").strip()
    nome = html.escape((data.get("nome") or "Cliente").strip())
    data_hora = html.escape((data.get("data_hora") or "").strip())
    servico = html.escape((data.get("servico") or "Atendimento").strip())

    if not para:
        return jsonify({
            "ok": False,
            "erro": "Informe o campo 'email'."
        }), 400
    try:
        enviar_email_resend(
            para,
            f"Confirmação de agendamento - {servico}",
            f"<p>Olá, <strong>{nome}</strong>!</p>"
            f"<p>Seu agendamento para <strong>{servico}</strong> foi registrado para "
            f"<strong>{data_hora}</strong>.</p>"
            f"<p>Equipe ApexWS</p>",
        )
    except Exception as exc:
        app.logger.error("Erro ao notificar agendamento: %s", exc)
        return jsonify({
            "ok": False,
            "erro": str(exc)
        }), 502
    
    return jsonify({
        "ok": True
    })

@app.route("/api/notificacoes/contrato", methods=["POST"])
@requer_api_key
def notificar_contrato():
    data = request.get_json(silent=True) or {}
    para = (data.get("email") or "").strip()
    nome = html.escape((data.get("nome") or "Cliente").strip())
    contrato = html.escape((data.get("contrato") or "Contrato").strip())
    vencimento = html.escape((data.get("vencimento") or "").strip())

    if not para:
        return jsonify({
            "ok": False,
            "erro": "Informe o campo 'email'."
        }), 400
    
    try:
        enviar_email_resend(
            para,
            f"Aviso de vencimento - {contrato}",
            f"<p>Olá, <strong>{nome}</strong>!</p>"
            f"<p>Seu contrato <strong>{contrato}</strong> vence em "
            f"<strong>{vencimento}</strong>.</p>"
            f"<p>Equipe ApexWS</p>",
        )
    except Exception as exc:
        app.logger.error("Erro ao notificar contrato: %s", exc)
        return jsonify({
            "ok": False,
            "erro": str(exc)
        }), 502
    
    return jsonify({
        "ok": True
    })

# ===== Tópico 3: Endpoint de cron (fallback para plano gratuito do Render) =====
@app.route("/api/cron/lembretes", methods=["GET", "POST"])
@requer_api_key
def cron_lembretes():
    sistema_url = os.getenv("SISTEMA_API_URL", "").rstrip("/")
    sistema_key = os.getenv("SISTEMA_API_KEY", "")
    destino = os.getenv("CONTATO_DESTINO", "contato@apexws.com.br")

    agendas = []
    contratos = []

    if sistema_url:
        headers = {"X-Api_Key": sistema_key} if sistema_key else {}
        try:
            resp = requests.get(
                f"{sistema_url}/api/pendencias-hoje",
                headers=headers,
                timeout=15,
            )
            resp.raise_for_status()
            dados = resp.json()
            agendas = dados.get("agendas") or []
            contratos = dados.get("contratos") or []
        except Exception as exc:
            app.logger.warning("Não foi possível consultar o sistema: %s", exc)

    hoje = datetime.date.today().strftime("%d/%m/%Y")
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

    try:
        enviar_email_resend(
            destino,
            f"[ApexWS] Resumo diário - {hoje}",
            f"<h2>Resumo do dia - {hoje}</h2>"
            f"<h3>Agendas</h3><ul>{linhas_agendas}</ul>"
            f"<h3>Contratos</h3><ul>{linhas_contratos}</ul>",
        )
    except Exception as exc:
        app.logger.error("Erro no cron de lembretes: %s", exc)
        return jsonify({
            "ok": False,
            "erro": str(exc)
        }),502
    
    return jsonify({
        "ok": True,
        "enviado_para": destino,
        "agendas": len(agendas),
        "contratos": len(contratos),
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=True)