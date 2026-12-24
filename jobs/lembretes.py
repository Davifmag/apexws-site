import os
import requests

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