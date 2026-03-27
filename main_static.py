import os
import re
import threading
import time

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import Response
from twilio.rest import Client

load_dotenv()

app = FastAPI()

# ---------------- CONFIG ---------------- #

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER")

twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

# ---------------- SESSION (FLOW ONLY) ---------------- #

user_sessions = {}


def get_session(user):
    return user_sessions.get(user, {"flow": None, "step": "start"})


def set_session(user, flow, step):
    user_sessions[user] = {"flow": flow, "step": step}


def clear_session(user):
    user_sessions[user] = {"flow": None, "step": "start"}


# ---------------- VALIDATION ---------------- #


def is_valid_dob(text):
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", text.strip()))


# ---------------- FLOW 1: ACCOUNT ACTIVATION ---------------- #


def account_activation_flow(user, msg, username):
    session = get_session(user)
    step = session["step"]

    if step == "start":
        set_session(user, "activation", "account")
        return (
            f"Hi {username}.\n\n"
            "I understand you're unable to transact because your account is inactive.\n\n"
            "I can help you resolve this right away.\n\n"
            "Please share your account number to begin."
        )

    elif step == "account":
        if msg != "1002003005":
            return "That does not match our records. Please enter the correct account number."

        set_session(user, "activation", "id")
        return (
            "Thank you.\n\n" "To verify your identity, please provide your ID number."
        )

    elif step == "id":
        if msg != "34567895":
            return "That ID number is incorrect. Please try again."

        set_session(user, "activation", "dob")
        return (
            "Great.\n\n" "Please provide your date of birth in the format YYYY-MM-DD."
        )

    elif step == "dob":
        if not is_valid_dob(msg):
            return "Invalid format. Please use YYYY-MM-DD."

        clear_session(user)
        return (
            "Thank you. Your identity has been successfully verified.\n\n"
            "Your account has now been successfully activated.\n\n"
            "You can now transact normally.\n\n"
            "Please let me know if you need any further assistance."
        )


# ---------------- FLOW 2: CARD BLOCK ---------------- #


def card_block_flow(user, msg, username):
    session = get_session(user)
    step = session["step"]

    if step == "start":
        set_session(user, "card", "confirm")
        return (
            f"Hi {username}.\n\n"
            "Prestige Branch is located along Ngong Road.\n\n"
            "Branch hours are 8:30 AM to 4:00 PM, Monday to Friday.\n\n"
            "However, you do not need to visit the branch to block your card.\n\n"
            "I can assist you with that immediately here.\n\n"
            "Would you like me to proceed?"
        )

    elif step == "confirm":
        if msg.lower() not in ["yes", "yes please", "go ahead", "proceed"]:
            return (
                "If you would like me to block your card, please confirm by saying yes."
            )

        set_session(user, "card", "account")
        return "Please provide your account number."

    elif step == "account":
        if msg != "1003004005":
            return "That account number is incorrect. Please try again."

        set_session(user, "card", "id")
        return "Please provide your ID number for verification."

    elif step == "id":
        if msg != "34567896":
            return "That ID number is incorrect. Please try again."

        set_session(user, "card", "done")
        return (
            "Your identity has been successfully verified.\n\n"
            "Your card has now been blocked.\n\n"
            "You are now protected from any unauthorized transactions.\n\n"
            "Is there anything else I can assist you with?"
        )

    elif step == "done":
        clear_session(user)
        return (
            "You're welcome.\n\n"
            "I'm glad I could help. Please feel free to reach out anytime."
        )


# ---------------- ROUTER ---------------- #


def simulate_response(user, message, username):
    msg = message.strip().lower()

    # FLOW TRIGGERS (always reset)
    if "can't transact" in msg or "account inactive" in msg:
        set_session(user, "activation", "start")
        return account_activation_flow(user, message, username)

    if "prestige" in msg or "block my card" in msg:
        set_session(user, "card", "start")
        return card_block_flow(user, message, username)

    # CONTINUE FLOW
    session = get_session(user)
    flow = session["flow"]

    if flow == "activation":
        return account_activation_flow(user, message, username)

    if flow == "card":
        return card_block_flow(user, message, username)

    # DEFAULT
    return (
        f"Hi {username}.\n\n"
        "I can help you with account access or card services.\n\n"
        "You can say:\n"
        "- I can't transact on my account\n"
        "- Where is Prestige Branch and can I block my card there urgently?\n"
        "- I need to block my card"
    )


# ---------------- WHATSAPP ---------------- #


def send_whatsapp_message(to, message):
    twilio_client.messages.create(
        body=message,
        from_=TWILIO_WHATSAPP_NUMBER,
        to=to,
    )


# ---------------- API ---------------- #


@app.post("/whatsapp")
async def whatsapp_webhook(request: Request):
    form = await request.form()

    user_msg = form.get("Body", "")
    user = form.get("From")
    username = form.get("ProfileName", "there")

    print("MESSAGE:", user_msg)

    def async_call():
        try:
            reply = simulate_response(user, user_msg, username)

            print("\n--- RESPONSE ---")
            print(reply)

            time.sleep(1)

            send_whatsapp_message(user, reply)

        except Exception as e:
            print("ERROR:", str(e))
            send_whatsapp_message(user, "Something went wrong. Please try again.")

    threading.Thread(target=async_call).start()

    return Response(
        content="<Response><Message>Connecting you to MARA...</Message></Response>",
        media_type="application/xml",
    )
