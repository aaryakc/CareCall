
from urllib.parse import parse_qs
from xml.sax.saxutils import escape

from fastapi import APIRouter, Request, Response

from voice.conversation import CareCallConversation
from voice.safety import check_emergency

router = APIRouter()
call_sessions = {}


def twiml(content):
    xml = f'<?xml version="1.0" encoding="UTF-8"?><Response>{content}</Response>'
    return Response(content=xml, media_type="application/xml")


def say(message):
    return f"<Say>{escape(str(message))}</Say>"


def gather(message):
    return (
        '<Gather input="speech" method="POST" '
        'action="/voice/respond" language="en-US" '
        'speechTimeout="auto" actionOnEmptyResult="true">'
        f"{say(message)}"
        "</Gather>"
    )


@router.post("/voice/incoming")
async def incoming_call(request: Request):
    body = await request.body()
    data = parse_qs(body.decode("utf-8"))

    call_sid = data.get("CallSid", [None])[0]

    if not call_sid:
        return twiml(say("Unable to start this call. Please try again.") + "<Hangup/>")

    conversation = CareCallConversation()
    call_sessions[call_sid] = conversation

    greeting = conversation.start()
    return twiml(gather(greeting))


@router.post("/voice/respond")
async def respond_to_call(request: Request):
    body = await request.body()
    data = parse_qs(body.decode("utf-8"))

    call_sid = data.get("CallSid", [None])[0]
    speech = data.get("SpeechResult", [""])[0].strip()

    conversation = call_sessions.get(call_sid)

    if conversation is None:
        return twiml(
            say("Your session has ended. Please call again.") + "<Hangup/>"
        )

    if not speech:
        return twiml(gather("I didn't catch that. Please say that again."))

    safety_result = check_emergency(speech)

    if safety_result["emergency"]:
        conversation.finished = True
        call_sessions.pop(call_sid, None)
        return twiml(say(safety_result["message"]) + "<Hangup/>")

    response = conversation.process_message(speech)

    if conversation.finished:
        call_sessions.pop(call_sid, None)
        return twiml(say(response) + "<Hangup/>")

    return twiml(gather(response))
