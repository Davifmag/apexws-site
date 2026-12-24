import os
import requests
from flask import Flask, request, jsonify, send_from_directory

app = Flask(__name__, static_folder="public", static_url_path="")

@app.route("/")
def home():
    return send_from_directory("public", "index.html")

@app.route("/api/contato", methods=["POST"])
def api_contato():
    data = request.get_json(silent=True) or {}
    nome = (data.get("nome") or "").strip()
    contato = (data.get("contato") or "").strip()
    assunto = (data.get("assunto") or "").strip()
    mensagem = (data.get("mensagem") or "").strip()

    if not nome or not contato or not mensagem:
        return jsonify({"ok": False, "erro": "Preencha nome, contato e mensagem."}), 400
    
    api_key = os.getenv("RESEND_API_KEY")
    remetente = os.getenv("RESEND_FROM", "ApexWS <onboarding@resend.dev>")
    destino = os.getenv("CONTATO_DESTINO", "contato@apexws.com.br")

    if not api_key:
        app.logger.error("RESEND_API_KEY não configurada.")
        return jsonify({"ok": False, "erro": "Serviço de e-Mail não configurado."}), 500
    
    payload = {
        "from": remetente,
        "to": [destino],
        "subject": f"[ApexWS] {assunto or 'Novo contato pelo site'}",
        "html": f"""
            <h2>Novo contato pelo site ApexWS</h2>
            <p><strong>Nome:</strong> {nome}</p>
            <p><strong>Contato:</strong> {contato}</p>
            <p><strong>Assunto:</strong> {assunto or 'Não informado'}</p>
            <p><strong>Mensagem:</strong></p>
            <p>{mensagem.replace(chr(10), '<br>')}</p>
            """,
    }

    # Se o campo contato for um e-Mail válido, permite responder direto
    if "@" in contato:
        payload["reply_to"] = contato

    response = requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=15,
    )

    if response.status_code not in (200, 201):
        app.logger.error("Erro Resend: %s - %s", response.status_code, response.text)
        return jsonify({"ok": False, "erro": "Falha ao enviar mensagem."}), 502
    
    return jsonify({"ok": True, "mensagem": "Mensagem enviada com sucesso!"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=True)