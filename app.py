import html
import os
import time
import requests
from collections import defaultdict, deque
from flask import Flask, request, jsonify, send_from_directory, render_template_string

app = Flask(__name__, static_folder="public", static_url_path="")

# Rate limit simples em memória: IP -> fila de timestamps
TENTATIVAS_POR_IP = defaultdict(deque)
JANELA_SEGUNDOS = 600   # 10 minutos
MAX_ENVIOS = 3          # máximo de envios por janela
TEMPO_MINIMO_FORM = 2   # segundos mínimos entre abrir e enviar

def ip_do_cliente():
    # No Render o cliente vai em X-Fowarded-For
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

@app.route("/")
def home():
    return send_from_directory("public", "index.html")

@app.route("/api/contato", methods=["POST"])
def api_contato():
    ip = ip_do_cliente()

    if rate_limit_excedido(ip):
        return jsonify({"ok": False, "erro": "Muitas tentativas. Aguarde alguns minutos."}), 429
    
    data  = request.get_json(silent=True) or {}

    # 1) Honeypot: se preenchido, é bot -> reponde OK falso sem enviar
    if (data.get("website") or "").strip():
        app.logger.warning("Spam bloqueado por honeypot | IP=%s", ip)
        return jsonify({"ok": True, "mensagem": "Recebido."}), 200
    
    # 2) Timestamp mínimo
    try:
        ts = int(data.get("ts") or 0)
    except (TypeError, ValueError):
        ts = 0
    if ts and (time.time() - ts) < TEMPO_MINIMO_FORM:
        app.logger.warning("Spam bloqueado por tempo mínimo | IP=%s", ip)
        return jsonify({"ok": False, "erro": "Envio muito rápido. Tente novamente."}), 400
    
    nome = (data.get("nome") or "").strip()[:120]
    contato = (data.get("contato") or "").strip()[:160]
    assunto = (data.get("assunto") or "").strip()[:160]
    mensagem = (data.get("mensagem") or "").strip()[:4000]

    if not nome or not contato or not mensagem:
        return jsonify({"ok": False, "erro": "Preencha nome, contato e mensagem."}), 400
    
    api_key = os.getenv("RESEND_API_KEY")
    remetente = os.getenv("RESEND_FROM", "contato@apexws.com.br")
    destino = os.getenv("CONTATO_DESTINO", "admin@apexws.com.br")

    if not api_key:
        app.logger.error("RESEND_API_KEY não configurada.")
        return jsonify({"ok": False, "erro": "Serviço de e-Mail não configurado."}), 500
    
    # Escapa HTML para evitar injeção no e-Mail
    nome_safe = html.scape(nome)
    contato_safe = html.scape(contato)
    assunto_safe = html.scape(assunto or "Novo contato pelo site")
    mensagem_safe = html.scape(mensagem).replace("\n", "<br>")

    payload = {
        "from": remetente,
        "to": [destino],
        "subject": f"[ApexWS] {assunto_safe}",
        "html": f"""
            <h2>Novo contato pelo site ApexWS</h2>
            <p><strong>Nome:</strong> {nome_safe}</p>
            <p><strong>Contato:</strong> {contato_safe}</p>
            <p><strong>Assunto:</strong> {assunto_safe}</p>
            <p><strong>Mensagem:</strong></p>
            <p>{mensagem_safe}</p>
            """,
    }

    if "@" in contato:
        payload["reply_to"] = contato
        
    try:
        response = requests.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=15,
        )
    except requests.ResquestException as exc:
        app.logger.exception("Erro de rede ao chamar Resend")
        return jsonify({"ok": False, "erro": f"Falha de conexão com serviço de e-Mail: {exc}"}), 502
    
    if response.status_code not in (200, 201):
        app.logger.error("Erro Resend: %s - %s", response.status_code, response.text)
        return jsonify({"ok": False, "erro": f"Falha ao enviar: {response.text}"}), 502
    
    return jsonify({"ok": True, "mensagem": "Mensagem enviada com sucesso!"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=True)

@app.errorhandler(404)
def pagina_nao_encontrada(_e):
    return render_template_string(open("public/404.html", encoding="utf-8").read()), 404