import os
import threading
import time

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import Response
from twilio.rest import Client

load_dotenv()

app = FastAPI()

# ---------------- CONFIG ---------------- #

TOKEN_ENDPOINT = os.getenv("TOKEN_ENDPOINT")

DIRECT_LINE_BASE = "https://europe.directline.botframework.com/v3/directline"

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER")

twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

user_sessions = {}

# ---------------- DIRECT LINE ---------------- #


def get_directline_token():
    res = requests.get(TOKEN_ENDPOINT, timeout=30)
    print("TOKEN STATUS:", res.status_code)

    data = res.json()

    # 🔐 Mask token
    token_preview = data.get("token", "")[:20] + "..." if data.get("token") else "None"
    print(f"TOKEN RECEIVED (masked): {token_preview}")
    print("EXPIRES IN:", data.get("expires_in"))
    print("CONVERSATION ID:", data.get("conversationId"))

    res.raise_for_status()

    token = data.get("token")
    if not token:
        raise RuntimeError(f"No token returned. Response: {data}")

    return token


def create_conversation(token):
    res = requests.post(
        f"{DIRECT_LINE_BASE}/conversations",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    print("CREATE CONVERSATION STATUS:", res.status_code)
    data = res.json()

    print("CREATE CONVERSATION STATUS:", res.status_code)
    print("CONVERSATION ID:", data.get("conversationId"))
    print("TOKEN RECEIVED (masked):", (data.get("token") or "")[:20] + "...")
    res.raise_for_status()
    data = res.json()
    return data["conversationId"], data["token"]


def get_conversation(user):
    if user in user_sessions:
        return user_sessions[user]

    token = get_directline_token()
    conv_id, token = create_conversation(token)

    user_sessions[user] = (conv_id, token)
    return conv_id, token


def send_message(conv_id, token, user, message):
    print("\n--- SENDING MESSAGE TO COPILOT ---")
    print("Conversation ID:", conv_id)
    print("User:", user)
    print("Message:", message)

    res = requests.post(
        f"{DIRECT_LINE_BASE}/conversations/{conv_id}/activities",
        headers={"Authorization": f"Bearer {token}"},
        json={"type": "message", "from": {"id": user}, "text": message},
    )

    print("SEND STATUS:", res.status_code)
    print("SEND RESPONSE:", res.text)

    res.raise_for_status()


def get_response(conv_id, token, user, retries=3, delay=2):
    for i in range(retries):
        print(f"\n--- POLLING COPILOT (Attempt {i+1}) ---")

        res = requests.get(
            f"{DIRECT_LINE_BASE}/conversations/{conv_id}/activities",
            headers={"Authorization": f"Bearer {token}"},
        )

        data = res.json()
        activities = data.get("activities", [])

        print("RAW RESPONSE:", data)

        for act in activities:
            # 🔥 Detect quota enforcement
            if act.get("type") == "trace":
                value = act.get("value", {})
                if value.get("ErrorCode") == "EnforcementMessageC2":
                    print("\nQUOTA HIT DETECTED")

            print("\nACTIVITY:")
            print("From:", act.get("from"))
            print("Type:", act.get("type"))
            print("Text:", act.get("text"))

        for act in reversed(activities):
            if (
                act.get("type") == "message"
                and act.get("from", {}).get("role") == "bot"
            ):
                text = act.get("text")
                if text:
                    print("\n--- BOT RESPONSE FOUND ---")
                    print(text)
                    return text

        time.sleep(delay)

    print("\n--- NO RESPONSE FROM COPILOT ---")
    return None


# ---------------- WHATSAPP ---------------- #


def send_delayed_whatsapp(to, message):
    def task():
        time.sleep(0.5)

        # twilio_client.messages.create(
        #     body="Processing your request...",
        #     from_=TWILIO_WHATSAPP_NUMBER,
        #     to=to,
        # )

        # time.sleep(1)

        twilio_client.messages.create(
            body=message,
            from_=TWILIO_WHATSAPP_NUMBER,
            to=to,
        )

    threading.Thread(target=task).start()


# ---------------- API ---------------- #


@app.get("/")
async def root():
    return {"status": "running"}


@app.post("/whatsapp")
async def whatsapp_webhook(request: Request):
    form = await request.form()

    user_msg = form.get("Body", "")
    user = form.get("From")

    print("MESSAGE:", user_msg)

    def async_call():
        try:
            conv_id, token = get_conversation(user)

            send_message(conv_id, token, user, user_msg)

            reply = get_response(conv_id, token, user)

            if not reply:
                reply = "Still processing your request..."

            if reply and "usage limit" in reply.lower():
                reply = "MARA is currently experiencing high traffic. Please try again shortly."

            print("\n--- FINAL REPLY TO WHATSAPP ---")
            print(reply)

            send_delayed_whatsapp(user, reply)

        except Exception as e:
            print("\n--- ERROR IN FLOW ---")
            print(str(e))
            send_delayed_whatsapp(user, "MARA is currently unavailable.")

    threading.Thread(target=async_call).start()

    return Response(
        content="<Response><Message>Routing your request to MARA...</Message></Response>",
        media_type="application/xml",
    )
