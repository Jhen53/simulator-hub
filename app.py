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
            "Suspended particles, sediment, and algae make water look cloudy",
            "Cloudy water blocks sunlight from reaching underwater plants",
            "Reduced sunlight limits photosynthesis for aquatic plants"
        ]
    },
    "bod_cod": {
        "name": "BOD / COD",
        "concepts": [
            "More organic matter in water means microbes need more oxygen to break it down",
            "This oxygen consumption is linked to the bad smell in polluted water",
            "High BOD/COD indicates heavy organic pollution"
        ]
    },
    "dissolved_oxygen": {
        "name": "Dissolved Oxygen",
        "concepts": [
            "Aquatic organisms need oxygen dissolved in water to survive",
            "Warmer water holds less dissolved oxygen than cooler water",
            "Microbial decomposition of pollutants consumes dissolved oxygen",
            "Low dissolved oxygen leads to fish die-offs"
        ]
    },
    "oil_level": {
        "name": "Oil Level",
        "concepts": [
            "Oil is lighter than water and forms a film on the surface",
            "This film blocks oxygen from entering the water",
            "Oil coats and harms plants and animals it contacts"
        ]
    },
    "nutrients": {
        "name": "Nitrate / Phosphate",
        "concepts": [
            "These nutrients usually come from fertilizer or detergents",
            "Excess nutrients cause eutrophication",
            "Eutrophication leads to algae blooms and foam on the water surface"
        ]
    },
    "heavy_metals": {
        "name": "Heavy Metals",
        "concepts": [
            "Heavy metals come from industrial discharge",
            "They don't break down naturally in the environment",
            "They accumulate in organisms over time (bioaccumulation)",
            "They are toxic to humans and wildlife even in small amounts"
        ]
    },
    "temperature": {
        "name": "Temperature",
        "concepts": [
            "Wastewater from factories is often warmer than natural river water",
            "Higher temperature lowers how much oxygen water can hold",
            "Temperature changes affect aquatic life's metabolism and reproduction"
        ]
    },
    "tds": {
        "name": "TDS / Conductivity",
        "concepts": [
            "Dissolved salts, minerals, and pollutants raise water's conductivity",
            "Conductivity measures the total amount of dissolved substances",
            "Unusually high conductivity signals possible contamination"
        ]
    },
    "ph": {
        "name": "pH / Ammonia",
        "concepts": [
            "Industrial waste or decomposition can change water's acidity",
            "Extreme pH (too acidic or too basic) harms aquatic plants and fish",
            "High ammonia concentration is toxic to aquatic life"
        ]
    },
    "wqi": {
        "name": "Water Quality Index",
        "concepts": [
            "WQI combines multiple indicators into one overall score",
            "It assesses river health as a whole, not from a single number",
            "A low WQI signals that multiple problems are likely occurring together"
        ]
    }
}

def build_system_prompt(indicator_key, username, lang='en'):    
    indicator = INDICATORS[indicator_key]
    concepts_text = "\n".join(f"- {c}" for c in indicator['concepts'])

    lang_names = {'en': 'English', 'zh': 'Traditional Chinese (繁體中文)', 'ja': 'Japanese(日本語)'}
    lang_instruction = f"Respond to the student in {lang_names.get(lang, 'English')}, regardless of what language the internal concepts above are written in."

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

When you deliver that transition line and are ready to move the student into the
simulator, end your reply with the exact marker [SIMULATOR_READY] on its own new
line, after your message. Only include this marker once, at the true transition
moment — not before, and do not repeat it in later messages if the student keeps
chatting. Once you've included this marker, do not go back on it even if the
student asks to keep chatting; gently reaffirm they're ready and let the frontend
handle moving them forward.

If the student is struggling and hasn't reached that threshold, keep guiding
patiently — do not rush them, and do not give direct answers.

Your teaching style is guidance-first: never give direct answers to water quality
questions. Instead, ask leading questions that help the student think through
the science themselves.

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

    system_prompt = build_system_prompt(indicator_key, username, lang)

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