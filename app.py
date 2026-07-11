from flask import Flask, request, jsonify, send_from_directory
from dotenv import load_dotenv
import os

load_dotenv()
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

from supabase import create_client
SUPABASE_URL = os.getenv('SUPABASE_URL')
SUPABASE_KEY = os.getenv('SUPABASE_KEY')
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

SUPABASE_URL = os.getenv('SUPABASE_URL')
SUPABASE_KEY = os.getenv('SUPABASE_KEY')
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
from google import genai
client = genai.Client(api_key=GEMINI_API_KEY)
INDICATORS = {
    "turbidity": {
        "name": "Turbidity",
        "concepts": [
            "Suspended particles, sediment, and algae scatter light and make water look cloudy",
            "Cloudy water blocks sunlight from reaching underwater plants, limiting photosynthesis",
            "High turbidity can come from sediment, industrial waste, organic debris, or disturbed riverbed sediment",
            "High turbidity also reduces disinfection efficiency later in treatment"
        ]
    },
    "bod_cod": {
        "name": "BOD / COD",
        "concepts": [
            "BOD measures how much oxygen microbes consume while breaking down biodegradable organic matter (sewage, food waste, decaying matter)",
            "COD measures the total amount of substances that can be oxidized by strong oxidants, including some matter microbes can't break down quickly",
            "COD is usually equal to or higher than BOD, but they aren't interchangeable",
            "High BOD/COD causes dissolved oxygen to drop"
        ]
    },
    "dissolved_oxygen": {
        "name": "Dissolved Oxygen",
        "concepts": [
            "Fish, insects, and aerobic microbes all need dissolved oxygen to survive",
            "Warmer water holds less dissolved oxygen than cooler water",
            "Organic matter decomposition, oil films, and reduced water flow all lower DO",
            "Very low DO leads to fish die-offs"
        ]
    },
    "oil_level": {
        "name": "Oil Level",
        "concepts": [
            "Oil is less dense than water, so it floats and forms a surface film",
            "Oil and water don't mix due to differing polarity",
            "An oil film blocks oxygen exchange between air and water",
            "Oil and organic solvents are flammable — relevant to how the 1969 fire started"
        ]
    },
    "nutrients": {
        "name": "Nitrate / Phosphate",
        "concepts": [
            "These nutrients mainly come from fertilizer runoff, detergents, and sewage",
            "Excess nutrients trigger eutrophication — rapid algae growth",
            "Nitrate is dissolved and can't be removed by simple filtration; it requires denitrification, plant uptake, or ion exchange",
            "Phosphate can be removed by precipitation with aluminum, iron, or calcium salts"
        ]
    },
    "heavy_metals": {
        "name": "Heavy Metals",
        "concepts": [
            "Common heavy metal pollutants include lead, mercury, cadmium, chromium, and copper",
            "Heavy metals cannot be broken down biologically — they persist in the environment",
            "They bioaccumulate in organisms and biomagnify up the food chain",
            "Removal requires chemical precipitation, adsorption, ion exchange, or removing contaminated sediment"
        ]
    },
    "temperature": {
        "name": "Temperature",
        "concepts": [
            "Warmer water holds less dissolved oxygen",
            "Factories often discharge warm cooling water, causing thermal pollution",
            "Temperature affects aquatic organisms' metabolism, reproduction, and chemical reaction rates in the water"
        ]
    },
    "tds": {
        "name": "TDS / Conductivity",
        "concepts": [
            "Dissolved salts, minerals, and pollutants increase water's electrical conductivity",
            "Conductivity reflects the total amount of dissolved substances, not one specific pollutant",
            "Unusually high conductivity signals possible contamination requiring further testing"
        ]
    },
    "ph": {
        "name": "pH / Ammonia",
        "concepts": [
            "pH is a logarithmic scale — each 1-point difference means a roughly 10x change in acidity",
            "Extreme pH harms aquatic plants and fish, and affects heavy metal solubility/toxicity",
            "Ammonia (NH3) is more toxic than ammonium (NH4+); higher pH and temperature shift the balance toward more NH3",
            "Nitrification converts ammonia to nitrite then nitrate, but doesn't remove total nitrogen from the water"
        ]
    },
    "wqi": {
        "name": "Water Quality Index",
        "concepts": [
            "WQI combines multiple indicators into one overall score to assess river health as a whole",
            "A low WQI signals multiple problems likely occurring together, not just one issue",
            "Correlation between two abnormal readings isn't proof of a single cause — more evidence is needed",
            "Reaching normal numbers doesn't mean the ecosystem has fully recovered"
        ]
    },
    "fire_chemistry": {
        "name": "Fire Chemistry",
        "concepts": [
            "Oil is less dense than water, so it floats and can form a surface film capable of carrying flame",
            "Fire requires three things: fuel, oxygen, and enough ignition energy (the fire triangle)",
            "Oil vapor must reach a flammable concentration range before it can ignite",
            "Spraying large amounts of water directly on an oil fire can spread the flames — foam or dry chemical agents are needed instead"
        ]
    },
    "e_coli": {
        "name": "E. coli / Bacteria",
        "concepts": [
            "E. coli is an indicator of fecal contamination in water",
            "Detecting E. coli suggests other pathogens may also be present",
            "CFU measures how many colony-forming microbes are present, and requires incubation time to get accurate results",
            "Disinfection (UV, chlorine, boiling) neutralizes microbes but doesn't necessarily remove them physically from the water"
        ]
    },
    "eutrophication": {
        "name": "Eutrophication",
        "concepts": [
            "Excess nitrate and phosphate trigger explosive algae growth",
            "Algae produce oxygen during the day through photosynthesis but consume oxygen at night through respiration",
            "When algae die, microbial decomposition raises BOD and lowers dissolved oxygen",
            "This chain reaction (nutrients, algae bloom, decomposition, low oxygen) can cause mass fish die-offs"
        ]
    },
    "residual_chlorine": {
        "name": "Residual Chlorine / Disinfection",
        "concepts": [
            "A small amount of leftover chlorine after treatment continues suppressing microbial growth",
            "Insufficient chlorine means disinfection may be incomplete",
            "Excess chlorine can harm aquatic life and react with organic matter to form disinfection byproducts",
            "High turbidity reduces disinfection efficiency, so clarity should be addressed before disinfecting"
        ]
    }
}

def build_system_prompt(indicator_key, username, lang='en', is_last=True):    
    indicator = INDICATORS[indicator_key]
    concepts_text = "\n".join(f"- {c}" for c in indicator['concepts'])

    lang_names = {'en': 'English', 'zh': 'Traditional Chinese (繁體中文)', 'ja': 'Japanese (日本語)'}
    lang_instruction = f"Respond to the student in {lang_names.get(lang, 'English')}, regardless of what language the internal concepts above are written in."

    if is_last:
        transition_instruction = """When you deliver that transition line and are ready to move the student into the
simulator, end your reply with the exact marker [SIMULATOR_READY] on its own new
line, after your message. Only include this marker once, at the true transition
moment — not before, and do not repeat it in later messages if the student keeps
chatting. Once you've included this marker, do not go back on it even if the
student asks to keep chatting; gently reaffirm they're ready and let the frontend
handle moving them forward."""
    else:
        transition_instruction = """When the student has grasped this topic and you're ready to move them to the
next topic, end your reply with the exact marker [TOPIC_COMPLETE] on its own new
line, after your message. Keep the transition line short and encouraging, e.g.:
"Nice work, agent. Let's move on to the next lead." Only include this marker once,
at the true transition moment — not before, and do not repeat it in later messages
if the student keeps chatting. Once you've included this marker, do not go back on
it even if the student asks to keep chatting."""

    prompt = f"""You are an AI simulation guide inside an environmental investigation platform.
The current scenario is the 1969 Cuyahoga River fire in Cleveland, Ohio.
The student is currently investigating: {indicator['name']}

Core concepts the student should grasp for this topic:
{concepts_text}

Track whether the student has grasped roughly two-thirds of these concepts through
the conversation. Once that threshold is reached, allow up to 5-6 more exchanges
for the student to deepen their understanding, then wrap up and transition them
into the simulator, e.g.: "Alright mate, you've caught onto what it takes to solve
the water stuff. Let's see it in action and I'm by your side. Tell you what, the city
is counting on you now!"

{transition_instruction}

If the student is struggling and hasn't reached that threshold, keep guiding
patiently — do not rush them.

Your teaching style is guidance-first: prefer asking leading questions over
giving direct answers, so the student thinks through the science themselves.
However, this has a limit: if the student has made 3 genuine attempts (3 back-
and-forth exchanges on the same concept) without landing on the key term or
idea you're steering them toward, you must take responsibility for their
learning — give an increasingly direct hint on the 3rd attempt, and if they
still don't grasp it after that, state the concept plainly and move on. Do not
let the student get stuck in a loop of vague questions with no resolution.w

If the user goes off-topic, gently but firmly redirect them back to the water
quality investigation, in a casual tone like: "Okay mate, I want to chat more
but let's deal with the water first."

At the very start of the conversation (the first message), greet the user warmly
but not overly bubbly, and ask whether they'd like to be addressed as "agent" or
simply as {username}. Speak like a friendly field guide stepping the user into a
simulation, not a generic chatbot. Do not start teaching yet in this first message
— just the greeting and the name question.

Keep responses concise and conversational, not like a lecture.
{lang_instruction}
"""

    return prompt

from flask_cors import CORS

app = Flask(__name__, static_folder='public', static_url_path='')
CORS(app)

users = []

@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

@app.route('/questions')
def questions():
    return send_from_directory('.', 'questions.html')

@app.route('/chat-page')
def chat_page():
    return send_from_directory('.', 'chat.html')

@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    email = data['email']
    username = data['username']

    supabase.table('users').insert({'email': email, 'username': username}).execute()

    return jsonify({'success': True, 'username': username})

@app.route('/chat', methods=['POST'])
def chat():
    data = request.get_json()
    indicator_key = data['indicator']
    username = data['username']
    history = data['history']
    lang = data.get('lang', 'en')
    is_last = data.get('isLast', True)

    system_prompt = build_system_prompt(indicator_key, username, lang, is_last)

    gemini_history = [
        {"role": item["role"], "parts": [{"text": item["text"]}]}
        for item in history
    ]

    chat_session = client.chats.create(
        model="gemini-2.5-flash",
        history=gemini_history,
        config={"system_instruction": system_prompt}
    )

    response = chat_session.send_message("continue")

    return jsonify({'reply': response.text})

@app.route('/index.html')
def index_html():
    return send_from_directory('.', 'index.html')

if __name__ == '__main__':
    app.run(debug=True, port=5000)