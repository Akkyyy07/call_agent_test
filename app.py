import os, hmac, json, logging, re
from flask import Flask, request, jsonify, Response
from dotenv import load_dotenv
from twilio.rest import Client
from twilio.request_validator import RequestValidator
from twilio.twiml.voice_response import VoiceResponse, Gather
from openai import OpenAI
load_dotenv()
app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
HISTORY = {}  # Local demo only. Use Redis/database for multi-worker production.
SYSTEM = os.getenv("AGENT_INSTRUCTIONS", "You are VANTARIS's helpful AI phone receptionist. Say you are an AI assistant. Be concise, polite and helpful. Respond in the caller's language (Hindi or English). Never invent prices, bookings, or commitments. Ask for a human when uncertain.")
BASE = os.getenv('PUBLIC_BASE_URL','').rstrip('/')
LANG = os.getenv('SPEECH_LANGUAGE','en-IN')
VOICE = os.getenv('TWILIO_VOICE','Polly.Aditi')

def xml(v): return Response(str(v), mimetype='text/xml')
def speak(v, message):
    try: v.say(message, voice=VOICE, language=LANG)
    except Exception: v.say(message)
def gather(v, prompt):
    g=Gather(input='speech', action=f'{BASE}/speech', method='POST', language=LANG, speech_timeout='auto', timeout=6, action_on_empty_result=True)
    speak(g,prompt);v.append(g)
def valid_twilio():
    token=os.getenv('TWILIO_AUTH_TOKEN','')
    if not token: return False
    signature=request.headers.get('X-Twilio-Signature','')
    # Public URL must match the webhook URL Twilio called (including query string).
    url=BASE+request.full_path.rstrip('?')
    return RequestValidator(token).validate(url, request.form, signature)
def require_twilio():
    if os.getenv('ALLOW_UNSIGNED_WEBHOOKS','false').lower()=='true' and os.getenv('APP_ENV')=='development': return True
    return valid_twilio()
@app.get('/')
def home(): return jsonify(status='ok',service='VANTARIS AI Voice Agent')
@app.post('/voice')
def voice():
    if not require_twilio(): return 'Invalid Twilio signature',403
    sid=request.form.get('CallSid','unknown'); HISTORY[sid]=[]
    v=VoiceResponse();speak(v,'Hello! This is the VANTARIS AI assistant. You are speaking with an AI.');gather(v,'How can I help you today?');v.redirect(f'{BASE}/voice-retry',method='POST');return xml(v)
@app.post('/voice-retry')
def retry():
    if not require_twilio():return 'Invalid Twilio signature',403
    v=VoiceResponse();gather(v,'I did not hear you. Please tell me how I can help.');speak(v,'Sorry, I could not hear you. Goodbye.');v.hangup();return xml(v)
@app.post('/speech')
def speech():
    if not require_twilio():return 'Invalid Twilio signature',403
    sid=request.form.get('CallSid','unknown');spoken=(request.form.get('SpeechResult') or '').strip()
    v=VoiceResponse()
    if not spoken:
        gather(v,'Could you please repeat that?');v.redirect(f'{BASE}/voice-retry',method='POST');return xml(v)
    if re.search(r'\b(stop|goodbye|bye|hang up)\b',spoken,re.I) or any(x in spoken for x in ['अलविदा','बंद करो']):
        speak(v,'Thank you for calling VANTARIS. Goodbye.');v.hangup();HISTORY.pop(sid,None);return xml(v)
    history=HISTORY.setdefault(sid,[])
    history.append({'role':'user','content':spoken});history[:]=history[-12:]
    try:
        client=OpenAI(api_key=os.environ['OPENAI_API_KEY'],timeout=15)
        result=client.chat.completions.create(model=os.getenv('OPENAI_MODEL','gpt-4o-mini'),messages=[{'role':'system','content':SYSTEM},*history],max_tokens=130,temperature=0.4)
        answer=(result.choices[0].message.content or 'Could you please repeat that?').strip()
        history.append({'role':'assistant','content':answer})
    except Exception:
        app.logger.exception('AI response failed')
        answer='I am having a technical issue right now. Please call again later.'
    gather(v,answer+' Anything else I can help with?');v.redirect(f'{BASE}/voice-retry',method='POST');return xml(v)
@app.post('/calls')
def calls():
    key=os.getenv('ADMIN_API_KEY','')
    if not key or not hmac.compare_digest(request.headers.get('X-Admin-Key',''),key):return jsonify(error='Unauthorized'),401
    if not BASE.startswith('https://'):return jsonify(error='PUBLIC_BASE_URL must be HTTPS'),400
    data=request.get_json(silent=True) or {}
    to=data.get('to','')
    if not re.fullmatch(r'\+[1-9]\d{7,14}',to):return jsonify(error='Use E.164 phone format'),400
    if data.get('consent_confirmed') is not True:return jsonify(error='Explicit recipient consent required'),400
    try:
        twilio=Client(os.environ['TWILIO_ACCOUNT_SID'],os.environ['TWILIO_AUTH_TOKEN'])
        call=twilio.calls.create(to=to,from_=os.environ['TWILIO_PHONE_NUMBER'],url=f'{BASE}/voice',method='POST')
        return jsonify(call_sid=call.sid,status=call.status),201
    except Exception:
        app.logger.exception('Twilio call failed');return jsonify(error='Call could not be placed; check server logs'),502
if __name__=='__main__':app.run(host='0.0.0.0',port=int(os.getenv('PORT','5000')),debug=False)
