import cloudscraper
import requests
import time
import re
import os
import sys
import pytz
import gc
import feedparser
import threading
import telebot
from datetime import datetime, timedelta, timezone
from queue import Queue
from bs4 import BeautifulSoup
from flask import Flask
from threading import Thread
from gtts import gTTS 
from deep_translator import GoogleTranslator
from google import genai
from groq import Groq
from apscheduler.schedulers.background import BackgroundScheduler

# --- SYSTEM ENCODING ---
sys.stdout.reconfigure(encoding='utf-8')

# ==========================================================
# ⚙️ CONFIGURATION & API KEYS
# ==========================================================
TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID") 
VIP_CHAT_ID = os.getenv("VIP_CHAT_ID")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
FINNHUB_KEY = os.getenv("FINNHUB_KEY")

if not all([TOKEN, CHAT_ID, GEMINI_API_KEY, GROQ_API_KEY]):
    print("⚠️ Warning: కొన్ని ముఖ్యమైన API Keys సెట్ చేయబడలేదు! దయచేసి చెక్ చేయండి.")

bot = telebot.TeleBot(TOKEN)
MODEL_NAME = "gemini-2.5-flash" 

# --- టైమ్‌జోన్ సెటప్స్ ---
IST = pytz.timezone("Asia/Kolkata")
US = pytz.timezone("US/Eastern")
EU = pytz.timezone("Europe/Berlin")
JP = pytz.timezone("Asia/Tokyo")
HK = pytz.timezone("Asia/Hong_Kong")

# ==========================================================
# 📊 DATA STORES & WATCHLISTS
# ==========================================================
rss_news_store = []
sent_links = set()
sent_news = set()
pinned_messages_store = []  
pulse_reports_store = []  
sent_alerts = {}
sudden_move_sent = {}
gap_alert_sent = {}
collected_news = []
last_sent_results = []
last_reset_date = datetime.now(IST).date()

MAX_NEWS = 5000
CLEAR_COUNT = 1000
ai_queue = Queue()
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

## 🔴 చంటి గారి 100% పక్కా మాస్టర్ వాచ్‌లిస్ట్
MY_WATCHLIST = [
    "ANANTRAJ", "ANANT RAJ", "APOLLO", "APOLLO HOSPITALS", "BBOX", "BLACK BOX", 
    "BEL", "BHARAT ELECTRONICS", "BHARTIARTL", "BHARTI AIRTEL", "AIRTEL", 
    "BLS", "BLS INTERNATIONAL", "BLUECLOUD", "BLUE CLOUD", "BSE", "BSE LTD",
    "CDSL", "CGPOWER", "CG POWER", "CHOLAFIN", "CHOLAMANDALAM", "CLEANMAX", "CLEAN MAX",
    "COFORGE", "DIXON", "DIXON TECH", "E2E", "E2E NETWORKS", "EIEL", "Enviro Infra Engineers Ltd", 
    "ETERNAL", "FRACTAL", "GMDCLTD", "GMDC", "GOKEX", "GOKALDAS EXPORTS", 
    "GROWW", "GRSE", "EMMVEE", "EMMVEE SOLAR", "EMMVEE PHOTOVOLTAIC", 
    "HAL", "HINDUSTAN AERONAUTICS", "HDFCBANK", "HDFC BANK", "HINDCOPPER", "HINDUSTAN COPPER",
    "IDEA", "VODAFONE IDEA", "IDFCFIRSTB", "IDFC FIRST", "INDIGO", "INTERGLOBE AVIATION",
    "INFY", "INFOSYS", "INTERARCH", "ITC", "ITCHOTELS", "ITC HOTELS", "JKTYRE", "JK TYRE",
    "JSWSTEEL", "JSW STEEL", "KALAMANDIR", "SAI SILKS", "KALYANKJIL", "KALYAN JEWELLERS", 
    "KAYNES", "KAYNES TECH", "KEC", "KEC INTERNATIONAL",
    "LEMONTREE", "LEMON TREE", "LENSKART", "LGEINDIA", "LG ELECTRONICS", "LT", "L&T", 
    "LARSEN", "M&M", "MAHINDRA", "MAZDOCK", "MAZAGON DOCK", "MCX", "MEESHO", 
    "NESTLEIND", "NESTLE", "NESTLE INDIA", "NH", "NARAYANA HRUDAYALAYA", 
    "NTPC", "NYKAA", "FSN E-COMMERCE","OLAELEC", "OLA ELECTRIC", "POLYCAB", "PROTEAN", 
    "RELIANCE", "RIL", "PROTEAN eGOV TECHNOLOGIES", "PROTEAN eGOV", "RELIANCE INDUSTRIES", "RELIANCE JIO", "RELIANCE RETAIL", 
    "SAILIFE", "SAI LIFE", "SBIN", "SBI", "STATE BANK", "SEPC", "SHAKTIPUMP", "SHakTI PUMPS",
    "SHRIRAMFIN", "SHRIRAM FINANCE", "SJS", "SJS ENTERPRISES", "SKIPPER", "SONACOMS", "SONA BLW",
    "SUZLON", "SUZLON ENERGY", "TATASTEEL", "TATA STEEL", "TCS", "TIPSMUSIC", "TIPS MUSIC",
    "TITAN", "TITAN COMPANY", "TVSMOTOR", "TVS MOTOR", "URBANCO", "URBAN COMPANY",
    "WABAG", "VA TECH WABAG", "WAAREEENER", "WAAREE ENERGIES", "YATHARTH", "YATHARTH HOSPITAL", 
    "YATRA", "YATRA ONLINE", "ZAGGLE", "ZAGGLE PREPAID"
]

MARKET_KEYWORDS = [
    "rbi rate", "repo rate", "rate cut", "rate hike", "fed decision", "fomc", "interest rate", "rate",
    "warsh", "kevin warsh", "malhotra", "sanjay malhotra", "shaktikanta", "shaktikanta das", "monetary policy", 
    "వడ్డీ రేటు", "రెపో రేటు",
    "budget 2026", "union budget", "budget", "gst rate change", "government policy", "corporate tax",
    "cabinet decision", "import duty", "export ban", "government decision", "govt decision", "gdp growth", 
    "us gdp", "cpi inflation", "india gdp", "inflation", "gdp", "cabinet meeting",
    "ప్రభుత్వ నిర్ణయం", "బడ్జెట్", "ద్రవ్యోల్బణం",
    "war", "strike", "strikes", "attack", "attacks", "military", "sanctions", "iran", "us-iran",
    "crude", "oil", "brent", "opec", "omc", "dollar", "crude spike", "above $", "surge",
    "యుద్ధం", "దాడి", "దాడులు", "సైనిక", "ఆంక్షలు", "ఇరాన్", "చమురు", "క్రూడ్", "డాలర్", "crude oil",
    "market crash", "circuit breaker", "scam", "sebi ban", "emergency", "urgent", "breaking",
    "అత్యవసర"
]

IMPORTANT_KEYWORDS = MARKET_KEYWORDS + [stock.lower() for stock in MY_WATCHLIST]

# --- GLOBAL MARKET CONFIG ---
news_feeds = [
    "https://www.forexlive.com/rss",
    "https://www.investing.com/rss/news_1.rss",
    "https://www.investing.com/rss/news_301.rss",
]

TIMINGS = {
    "GIFT Nifty": ("06:30", "02:45"),
    "Nikkei (Japan)": ("05:30", "11:30"),
    "Hang Seng (HK)": ("06:45", "13:30"),
    "DAX (Germany)": ("12:30", "21:00"),
    "FTSE (UK)": ("12:30", "21:00"),
    "Dow Jones (US)": ("19:00", "01:30"),
    "Nasdaq (US)": ("19:00", "01:30"),
    "S&P 500 (US)": ("19:00", "01:30"),
    "Gold (Commodity)": ("04:30", "03:30"),
    "Silver (Commodity)": ("04:30", "03:30"),
    "Brent Oil": ("05:30", "03:30"),
    "WTI Crude (US Oil)": ("03:30", "02:30"),
    "US 10Y Yield": ("18:30", "03:30"),
    "Bitcoin (Daily)": ("05:30", "05:29"),
}

symbols = {
    "GIFT Nifty": "^NSEI", 
    "Dow Jones (US)": "^DJI",
    "Nasdaq (US)": "^IXIC",
    "S&P 500 (US)": "^GSPC",
    "Nikkei (Japan)": "^N225",
    "Hang Seng (HK)": "^HSI",
    "DAX (Germany)": "^GDAXI",
    "FTSE (UK)": "^FTSE",
    "Gold (Commodity)": "GC=F",
    "Silver (Commodity)": "SI=F",
    "Brent Oil": "BZ=F",
    "WTI Crude (US Oil)": "CL=F",
    "Bitcoin (Daily)": "BTC-USD",
    "US 10Y Yield": "^TNX",
}

# 🔥 మీ కొత్త ఇంపార్టెంట్ ఈవెంట్స్ లిస్ట్ ఇక్కడ అప్‌డేట్ చేశాను సార్
IMPORTANT_EVENTS = [
    "GDP Growth Rate", "India Fiscal Year GDP Growth", "Inflation Rate YoY", 
    "WPI Inflation YoY", "Industrial Production YoY", "RBI Interest Rate Decision", 
    "Fed Interest Rate Decision", "BoJ Interest Rate Decision", "ECB Interest Rate Decision", 
    "FOMC Minutes", "Non Farm Payrolls", "Initial Jobless Claims", "Retail Sales YoY", 
    "NBS Manufacturing PMI", "Union Budget", "Election Results", "Housing Starts", 
    "New Home Sales", "Existing Home Sales", "Market Holiday", "CPI", "Consumer Price Index", 
    "Producer Price Index", "Core PCE Price Index", "Personal Income",
    "Unemployment Rate", "HSBC Manufacturing PMI Final", "Manufacturing Production YoY", "Government Budget Value"  
] 

# ==========================================================
# 🔍 LOGGING & CORE UTILITIES
# ==========================================================
def log(msg, level="INFO"):
    print(f"[{datetime.now(IST).strftime('%H:%M:%S')}] [{level}] {msg}")

def translate_to_telugu(text):
    try:
        return GoogleTranslator(source='auto', target='te').translate(text)
    except:
        return text 

def translate(text):
    return translate_to_telugu(text)

def safe_html_text(text):
    if not text: return ""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def safe_html_url(url):
    if not url: return ""
    return str(url).replace("&", "&amp;").replace('"', '&quot;').replace("'", "&#39;")

def clean_html_tags(text):
    if not text: return ""
    return re.sub('<[^>]+>', '', text).strip()

def check_if_important(text_to_check):
    if not text_to_check: return False
    lowercase_text = text_to_check.lower()
    for keyword in IMPORTANT_KEYWORDS:
        if re.search(r'\b' + re.escape(keyword) + r'\b', lowercase_text):
            return True
    return False

def is_duplicate_news(new_title):
    if not new_title: return False
    def clean_for_compare(t):
        return set(re.findall(r'\w+', t.lower()))
    new_words = clean_for_compare(new_title)
    if not new_words: return False
    now = datetime.now(IST)
    cutoff = now - timedelta(minutes=15)
    for n in reversed(rss_news_store):
        if isinstance(n, dict) and n.get('time') >= cutoff:
            existing_words = clean_for_compare(n.get('title', ''))
            if not existing_words: continue
            intersection = new_words.intersection(existing_words)
            smaller_len = min(len(new_words), len(existing_words))
            if smaller_len > 0:
                match_percentage = (len(intersection) / smaller_len) * 100
                if match_percentage >= 80:
                    return True
    return False

# ==========================================================
# 💬 TELEGRAM MESSAGE SENDING HANDLERS
# ==========================================================
def send_long_message(chat_id, text, parse_mode='HTML'):
    if len(text) <= 3800:
        try:
            bot.send_message(chat_id, text, parse_mode=parse_mode, disable_web_page_preview=True)
        except Exception as e:
            log(f"⚠️ HTML Parse Error, sending plain text: {e}", "WARNING")
            clean_text = clean_html_tags(text)
            bot.send_message(chat_id, clean_text)
        return

    log("⚠️ Message too long, splitting...", "WARNING")
    lines = text.split('\n\n')
    current_chunk = ""
    for line in lines:
        if len(current_chunk) + len(line) + 2 > 3800:
            try:
                bot.send_message(chat_id, current_chunk, parse_mode=parse_mode, disable_web_page_preview=True)
            except Exception as e:
                log(f"⚠️ Chunk HTML Error, sending plain: {e}", "WARNING")
                bot.send_message(chat_id, clean_html_tags(current_chunk))
            current_chunk = line + '\n\n'
        else:
            current_chunk += line + '\n\n'
    
    if current_chunk:
        try:
            bot.send_message(chat_id, current_chunk, parse_mode=parse_mode, disable_web_page_preview=True)
        except Exception as e:
            log(f"⚠️ Final Chunk HTML Error, sending plain: {e}", "WARNING")
            bot.send_message(chat_id, clean_html_tags(current_chunk))

def safe_send(msg, chat_id=CHAT_ID, parse_mode="HTML", disable_preview=False):
    MAX_LENGTH = 4000
    if len(msg) > MAX_LENGTH:
        parts = [msg[i:i+MAX_LENGTH] for i in range(0, len(msg), MAX_LENGTH)]
    else:
        parts = [msg]

    for part in parts:
        for i in range(3):
            try:
                bot.send_message(chat_id, part, parse_mode=parse_mode, disable_web_page_preview=disable_preview)
                break
            except Exception as e:
                print(f"Retry {i+1}: {e}")
                time.sleep(3)

# 👑 VIP వాయిస్ మరియు అలర్ట్స్ ఫంక్షన్ (WinError 32 బగ్ ఫిక్స్‌తో సహా)
def send_vip_voice_alert(text, image_url=None, source_type="NORMAL"):
    if not VIP_CHAT_ID: return
    try:
        cleaned_msg_body = text
        bad_headers = [
            "🚨🚨 <b>IMPORTANT MARKET ALERT</b> 🚨🚨\n\n",
            "🚀 <b>IMPORTANT X UPDATE</b> 🚨\n\n",
            "👑 <b>[VIP PREMIUM ALERT]</b> 👑\n\n",
            "⚡ <b>🎯 30-MINUTES MARKET PULSE</b>"
        ]
        for header in bad_headers:
            cleaned_msg_body = cleaned_msg_body.replace(header, "")
            
        if cleaned_msg_body.startswith("📌 "):
            cleaned_msg_body = cleaned_msg_body.replace("📌 ", "", 1)

        clean_text = clean_html_tags(cleaned_msg_body)
        clean_text = re.sub(r'https?://\S+', '', clean_text) 
        clean_text = re.sub(r'Read More in Telugu\s*\|\s*English Original', '', clean_text, flags=re.IGNORECASE) 
        
        pure_speech_text = " ".join(re.findall(r'[\u0c00-\u0c7fa-zA-Z0-9\s\.\,\-\%]+', clean_text))
        pure_speech_text = re.sub(r'\s+', ' ', pure_speech_text).strip()
        
        if not pure_speech_text: return
            
        unique_id = datetime.now(IST).strftime('%H%M%S_%f')
        audio_file = f"vip_alert_{unique_id}.ogg"
        
        tts = gTTS(text=pure_speech_text, lang='te', slow=False)
        tts.save(audio_file)
        
        if source_type == "NORMAL":
            vip_header = "<b>🌍 NRSS</b>\n\n"
        elif source_type == "X":
            vip_header = "<b>🐦 XRSS</b>\n\n"
        else:
            vip_header = f"<b>👑 {source_type}</b>\n\n"
            
        final_vip_msg = f"{vip_header}{cleaned_msg_body}"
        
        if image_url and str(image_url).startswith('http'):
            try:
                bot.send_photo(VIP_CHAT_ID, image_url, caption=final_vip_msg[:1024], parse_mode='HTML')
            except Exception as img_err:
                log(f"⚠️ Direct photo HTML parsing failed, trying Plain Text caption: {img_err}", "WARNING")
                try:
                    plain_vip_msg = clean_html_tags(final_vip_msg)
                    bot.send_photo(VIP_CHAT_ID, image_url, caption=plain_vip_msg[:1024])
                except Exception as plain_img_err:
                    log(f"⚠️ Plain photo failed, trying web preview: {plain_img_err}", "WARNING")
                    preview_msg = f'<a href="{image_url}">‌</a>{final_vip_msg}'
                    try:
                        bot.send_message(VIP_CHAT_ID, preview_msg, parse_mode='HTML', disable_web_page_preview=False)
                    except Exception:
                        bot.send_message(VIP_CHAT_ID, clean_html_tags(preview_msg), disable_web_page_preview=False)
        else:
            try:
                send_long_message(VIP_CHAT_ID, final_vip_msg, parse_mode='HTML')
            except Exception:
                send_long_message(VIP_CHAT_ID, clean_html_tags(final_vip_msg))
            
        # 🔥 [🎯 WinError 32 పక్కా లాక్ రిలీజ్ ఫిక్స్]
        if os.path.exists(audio_file):
            try:
                with open(audio_file, 'rb') as voice:
                    bot.send_voice(VIP_CHAT_ID, voice, caption="🎙️ <b>[VIP PULSE VOICE]</b>", parse_mode='HTML')
                time.sleep(0.5) 
                if os.path.exists(audio_file):
                    os.remove(audio_file)
            except Exception as file_err:
                log(f"⚠️ Voice file clean up handling: {file_err}", "WARNING")
            
        log(f"🚀 VIP {source_type} Alert Sent successfully.")
    except Exception as e:
        log(f"❌ VIP Alert Process Error: {e}", "ERROR")

def get_image_url(entry):
    try:
        if hasattr(entry, 'media_content') and entry.media_content:
            url = entry.media_content[0]['url']
            if str(url).startswith('http'): return url
            
        summary_raw = entry.get('summary') or entry.get('description') or ""
        soup = BeautifulSoup(str(summary_raw), 'html.parser')
        img = soup.find('img')
        if img and img.get('src'):
            url = img['src']
            if str(url).startswith('http'): return url
            
        if hasattr(entry, 'links'):
            for link in entry.links:
                if 'image' in link.get('type', ''):
                    return link.get('href')
    except: 
        return None
    return None

def manage_memory():
    global rss_news_store
    if len(rss_news_store) > MAX_NEWS:
        rss_news_store = rss_news_store[CLEAR_COUNT:]
        log(f"✅ Memory cleaned.")

def auto_unpin_old_messages():
    global pinned_messages_store
    now = datetime.now(IST)
    cutoff_time = now - timedelta(days=2)
    remaining_pins = []
    for item in pinned_messages_store:
        if item["time"] < cutoff_time:
            try:
                bot.unpin_chat_message(CHAT_ID, item["message_id"])
            except Exception as e:
                log(f"⚠️ Unpin Error: {e}", "WARNING")
        else:
            remaining_pins.append(item)
    pinned_messages_store = remaining_pins

# ==========================================================
# 🤖 AI ENGINE CLIENTS & METHODS
# ==========================================================
client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

def safe_gemini(prompt):
    if not client: return "AI Key Error"
    for i in range(3):
        try:
            response = client.models.generate_content(model=MODEL_NAME, contents=prompt)
            return response.text
        except Exception as e:
            print(f"Gemini Retry {i+1}: {e}")
            time.sleep(5)
    return "AI అందుబాటులో లేదు"

def ask_gemini_raw(prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_NAME}:generateContent?key={GEMINI_API_KEY}"
    headers = {'Content-Type': 'application/json'}
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            return response.json()['candidates'][0]['content']['parts'][0]['text']
    except Exception as e:
        log(f"Gemini API Exception: {e}", "ERROR")
    return None

groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

def ask_groq_raw(prompt):
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
    payload = {"model": "llama-3.3-70b-versatile", "messages": [{"role": "user", "content": prompt}]}
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            return response.json()['choices'][0]['message']['content']
    except Exception as e: print(f"Groq Exception: {str(e)}")
    return None

def get_groq_analysis(prompt_text):
    if not groq_client: return "Groq Client Not Init"
    max_retries = 3
    for attempt in range(max_retries):
        try:
            chat_completion = groq_client.chat.completions.create(
                messages=[{"role": "user", "content": f"మీరు ఒక స్టాక్ మార్కెట్ నిపుణుడు. ఈ డేటాను చదివి, చంటి గారికి అర్థమయ్యేలా 2-3 సులభమైన తెలుగు వాక్యాల్లో విశ్లేషణ ఇవ్వండి. మార్కెట్ పెరుగుతుందా లేదా తగ్గుతుందా అని చెప్పండి: {prompt_text}"}],
                model="llama-3.3-70b-versatile",
            )
            return chat_completion.choices[0].message.content 
        except Exception as e:
            log(f"Groq AI Error (Attempt {attempt+1}): {e}")
            time.sleep(5)
    return "AI విశ్లేషణ ప్రస్తుతం అందుబాటులో లేదు." 

# ==========================================================
# 📈 MARKET DATA ENGINE & GAP ALERTS
# ==========================================================
def is_market_open(name):
    now_ist = datetime.now(IST)
    if "Bitcoin" in name or "BTC" in name: return "🟢"
    if any(x in name for x in ["GIFT Nifty", "WTI Crude", "Brent", "Gold", "Silver"]): return "🟢"

    mapping = {
        "Nikkei": (JP, "09:00", "15:00"), "Hang Seng": (HK, "09:30", "16:00"),
        "DAX": (EU, "09:00", "17:30"), "FTSE": (EU, "08:00", "16:30"),
        "Dow": (US, "09:30", "16:00"), "Nasdaq": (US, "09:30", "16:00"), 
        "S&P": (US, "09:30", "16:00"), "10Y": (US, "08:00", "17:00")
    }
    for key, (tz, start, end) in mapping.items():
        if key in name:
            now_local = now_ist.astimezone(tz).time()
            if datetime.strptime(start, "%H:%M").time() <= now_local < datetime.strptime(end, "%H:%M").time(): return "🟢"
            return "🔴"
    return "🔴" 

def get_data(symbol):
    try:
        r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}", headers=HEADERS, timeout=10)
        result = r.json()["chart"]["result"][0]
        meta = result["meta"]
        price = meta.get("regularMarketPrice") or meta.get("previousClose")
        if (price is None or price == 0) and "indicators" in result:
            closes = [c for c in result["indicators"]["quote"][0].get("close", []) if c]
            if closes: price = closes[-1]
        prev_close = meta.get("previousClose") or meta.get("chartPreviousClose")
        return price, prev_close
    except: return None, None 

def check_gap_alert(name, price, prev_close, current_date):
    if not price or not prev_close: return
    gap_percent = ((price - prev_close) / prev_close) * 100
    gap_key = f"{name}_{current_date}_gap"
    if gap_key not in gap_alert_sent and abs(gap_percent) >= 1.0:
        direction = "📈 **GAP UP**" if gap_percent > 0 else "📉 **GAP DOWN**"
        safe_send(f"🚨 <b>GAP ALERT!</b>\n\n{name}\n{direction}: {gap_percent:+.2f}%\nCurrent: {price:.2f} | Prev Close: {prev_close:.2f}")
        gap_alert_sent[gap_key] = True 

def fetch_economic_calendar(days=1):
    try:
        now_ist = datetime.now(IST)
        start_date = now_ist.strftime('%Y-%m-%d')
        end_date = (now_ist + timedelta(days=days)).strftime('%Y-%m-%d')
        url = f"https://finnhub.io/api/v1/calendar/economic?from={start_date}&to={end_date}&token={FINNHUB_KEY}"
        res = requests.get(url, timeout=25)
        if res.status_code != 200: return f"❌ Finnhub API Error: {res.status_code}"

        data = res.json()
        events = data.get("economicCalendar", [])
        if not events: return "ఈ రోజు ఎటువంటి ఆర్థిక ఈవెంట్స్ లేవు."

        events.sort(key=lambda x: x.get("time", ""))
        report = ""
        found_any = False
        targets = ["IN", "US", "JP", "CN", "EU", "GB"]

        for item in events:
            event_name = item.get("event", "").strip()
            country = item.get("country", "").strip()
            actual = item.get("actual")
            estimate = item.get("estimate")
            previous = item.get("previous")
            
            if not any(t in country for t in targets): continue
            if days > 1 and not any(imp in event_name for imp in IMPORTANT_EVENTS): continue

            event_time_raw = item.get("time", "")
            if not event_time_raw: continue
            try: event_time_ist = datetime.fromisoformat(event_time_raw.replace("Z", "+00:00")).astimezone(IST)
            except: continue

            if event_time_ist >= now_ist or days > 1:
                telugu_name = translate_to_telugu(event_name)
                time_format = '%I:%M %p' if days == 1 else '%d-%b %I:%M %p'
                report += f"📅 <b>{event_time_ist.strftime(time_format)}</b>\n🌍 {country} | {event_name}\n📝 {telugu_name}\n"
                if actual is not None: report += f"✅ Actual: <b>{actual}</b> | Est: {estimate} | Prev: {previous}\n"
                report += "──────────────────\n\n"
                found_any = True
        return report if found_any else "ముఖ్యమైన ఆర్థిక ఈవెంట్స్ లేవు చంటి గారు."
    except Exception as e: return f"❌ సమస్య వచ్చింది: {str(e)[:150]}"

# ==========================================================
# 🎯 [🎯 మోడిఫైడ్ లైవ్ రిజల్ట్ చెకర్ - విఐపీ ఫిల్టర్ లాజిక్]
# ==========================================================
def check_for_live_updates():
    global last_sent_results
    try:
        today = datetime.now(IST).strftime('%Y-%m-%d')
        url = f"https://finnhub.io/api/v1/calendar/economic?from={today}&to={today}&token={FINNHUB_KEY}"
        res = requests.get(url, timeout=20).json()
        for item in res.get("economicCalendar", []):
            event_name = item.get("event", "")
            country = item.get("country", "")
            actual = item.get("actual")
            event_id = f"{event_name}_{country}_{actual}"
            
            if actual is not None and event_id not in last_sent_results:
                if any(c in country for c in ["IN", "US", "JP", "CN", "EU"]):
                    estimate = item.get('estimate', 'N/A')
                    prev = item.get('previous', 'N/A')
                    
                    # ఏఐ విశ్లేషణ మరియు తెలుగు అనువాదం
                    ai_analysis = get_groq_analysis(f"Event: {event_name}, Actual: {actual}, Expected: {estimate}, Country: {country}")
                    telugu_event_name = translate_to_telugu(event_name)
                    
                    # మాస్టర్ టెంప్లేట్ మెసేజ్ బాడీ
                    msg = (
                        f"🔔 <b>లైవ్ రిజల్ట్ అప్‌డేట్! ({country})</b>\n"
                        f"──────────────────────\n"
                        f"📊 <b>ఈవెంట్:</b> {event_name}\n"
                        f"📝 <b>వివరణ:</b> {telugu_event_name}\n\n"
                        f"✅ <b>Actual:</b> <code>{actual}</code>\n"
                        f"📉 <b>Expected:</b> {estimate}\n"
                        f"🔄 <b>Previous:</b> {prev}\n"
                        f"──────────────────────\n"
                        f"🤖 <b>AI విశ్లేషణ:</b>\n{ai_analysis}"
                    )
                    
                    # 1. 🎯 అన్ని రకాల ఈవెంట్స్ ముందుగా సాధారణ ఛానెల్‌కు పక్కాగా వెళ్తాయి సార్[cite: 2]
                    safe_send(msg)
                    
                    # 2. 👑 కేవలం IMPORTANT_EVENTS లిస్ట్‌లో మ్యాచింగ్ ఉన్నవి మాత్రమే విఐపీ ఛానెల్‌కు వాయిస్‌తో వెళ్తాయి[cite: 1, 2]
                    is_vip_event = any(imp.lower() in event_name.lower() for imp in IMPORTANT_EVENTS)
                    
                    if is_vip_event and VIP_CHAT_ID:
                        log(f"🚀 VIP Important Event Detected: {event_name}. Pushing to VIP Channel...")
                        send_vip_voice_alert(msg, image_url=None, source_type="VIP LIVE ECONOMIC UPDATE")
                    
                    last_sent_results.append(event_id)
    except Exception as e:
        log(f"❌ Live Economic Update Error: {e}", "ERROR")

# ==========================================================
# 🔄 LIVE RSS LOOPS & FEEDS
# ==========================================================
RSS_FEEDS = {
    "CNBC": "https://www.cnbctv18.com/commonfeeds/v1/cne/rss/latest.xml",
    "Economic Times": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
}

X_RSS_FEEDS = {
    "NDTV Profit (X)": "https://nitter.net/NDTVProfitIndia/rss",
    "ET NOW (X)": "https://nitter.net/ETNOWlive/rss",
    "Redbox X": "https://nitter.net/REDBOXINDIA/rss" 
}

def clean_x_text(text):
    junk = [r'http\S+', r'www\.\S+', r'@\w+', r'#\w+', r'⤵️', r'\|']
    for p in junk: text = re.sub(p, '', text, flags=re.IGNORECASE)
    return clean_html_tags(re.sub(r'\s+', ' ', text).strip())

def fetch_normal_rss():
    log("🌍 NORMAL RSS STARTED...")
    while True:
        for name, url in RSS_FEEDS.items():
            try:
                res = requests.get(url, headers=HEADERS, timeout=15)
                feed = feedparser.parse(res.content)
                if not feed.entries: continue

                for entry in feed.entries[:10]:
                    link = entry.get("link", "").strip()
                    title = clean_html_tags(entry.get("title", ""))
                    tel_title = translate(title)

                    if not link or link in sent_links or is_duplicate_news(tel_title) or is_duplicate_news(title): continue
                    sent_links.add(link)
                    
                    summary_raw = entry.get("summary") or entry.get("description") or ""
                    clean_desc = clean_html_tags(summary_raw).replace("\n", " ")
                    tel_desc = translate(clean_desc[:800])
                    is_important = check_if_important(title) or check_if_important(tel_title)
                    g_trans_url = f"https://translate.google.com/translate?sl=en&tl=te&u={link}"

                    msg = (
                        f"{'🚨🚨 <b>IMPORTANT MARKET ALERT</b> 🚨🚨' if is_important else '📌 '}<b>{safe_html_text(tel_title)}</b>\n\n"
                        f"🇬🇧 <b>English Title:</b>\n{safe_html_text(title)}\n\n"
                        f"🇮🇳 <b>తెలుగు సమ్మరీ:</b>\n{safe_html_text(tel_desc)}\n\n"
                        f"🌐 <b>{safe_html_text(name)}</b>\n"
                        f'🔗 <a href="{safe_html_url(g_trans_url)}">Read More in Telugu</a> | <a href="{safe_html_url(link)}">English Original</a>'
                    )
                    ist_now = datetime.now(IST)
                    rss_news_store.append({"time": ist_now, "type": "NORMAL", "source": name, "title": tel_title, "desc": tel_desc, "link": link, "full_text": title + " " + clean_desc})
                    manage_memory()

                    normal_image_url = get_image_url(entry)
                    try:
                        sent_msg = bot.send_message(CHAT_ID, msg, parse_mode='HTML', disable_web_page_preview=False)
                        if is_important:
                            bot.pin_chat_message(CHAT_ID, sent_msg.message_id, disable_notification=False)
                            pinned_messages_store.append({"message_id": sent_msg.message_id, "time": ist_now})
                            auto_unpin_old_messages()
                            if VIP_CHAT_ID: send_vip_voice_alert(msg, image_url=normal_image_url, source_type="NORMAL")
                    except Exception as e: log(f"❌ Telegram error: {e}", "ERROR")
                    time.sleep(1)
            except Exception as e: log(f"❌ RSS Error {name}: {e}", "ERROR")
        time.sleep(120)

def fetch_x_rss():
    log("🐦 X RSS STARTED...")
    scraper = cloudscraper.create_scraper()
    while True:
        for name, url in X_RSS_FEEDS.items():
            try:
                res = scraper.get(url, timeout=20)
                if res.status_code != 200: continue
                feed = feedparser.parse(res.content)

                for entry in feed.entries[:5]:
                    link = entry.get("link", "").strip()
                    title = clean_x_text(entry.get("title", ""))
                    tel_title = translate(title)

                    if not link or link in sent_links or is_duplicate_news(tel_title) or is_duplicate_news(title): continue
                    sent_links.add(link)
                    is_important = check_if_important(title) or check_if_important(tel_title)
                    g_trans_url = f"https://translate.google.com/translate?sl=en&tl=te&u={link}"

                    header = "🚀 <b>IMPORTANT X UPDATE</b> 🚨\n\n" if is_important else f"🚀 <b>{safe_html_text(name)} Update</b>\n\n"
                    msg = f"{header}📌 <b>{safe_html_text(tel_title)}</b>\n\n🇬🇧 {safe_html_text(title)}\n\n🔗 <a href='{safe_html_url(g_trans_url)}'>Read More in Telugu</a> | <a href='{safe_html_url(link)}'>English Original</a>"
                    
                    ist_now = datetime.now(IST)
                    rss_news_store.append({"time": ist_now, "type": "X", "source": name, "title": tel_title, "link": link})
                    manage_memory()

                    image_url = get_image_url(entry)
                    try:
                        if image_url:
                            try: sent_msg = bot.send_photo(CHAT_ID, image_url, caption=msg[:1024], parse_mode='HTML')
                            except Exception: sent_msg = bot.send_photo(CHAT_ID, image_url, caption=clean_html_tags(msg)[:1024])
                        else:
                            sent_msg = bot.send_message(CHAT_ID, msg, parse_mode='HTML', disable_web_page_preview=False)
                        
                        if is_important:
                            bot.pin_chat_message(CHAT_ID, sent_msg.message_id, disable_notification=False)
                            pinned_messages_store.append({"message_id": sent_msg.message_id, "time": ist_now})
                            auto_unpin_old_messages()
                            if VIP_CHAT_ID: send_vip_voice_alert(msg, image_url=image_url, source_type="X")
                    except Exception as e: log(f"❌ X Telegram Error: {e}", "ERROR")
                    time.sleep(2)
            except Exception as e: log(f"❌ X RSS Error {name}: {e}", "ERROR")
        time.sleep(120)

# ==========================================================
# ⏱️ AI FILTER LOOP & CRONS (30-MIN APERIODIC & INTERNALS)
# ==========================================================
def half_hourly_market_pulse_loop():
    global pulse_reports_store
    log("⏱️ 30 MINUTE AI SMART PULSE THREAD STARTED...")
    while True:
        now = datetime.now(IST)
        minutes_to_add = 30 - (now.minute % 30)
        next_run = (now + timedelta(minutes=minutes_to_add)).replace(second=0, microsecond=0)
        time.sleep((next_run - now).total_seconds())
        
        if not (6 <= next_run.hour <= 22) or (next_run.hour == 22 and next_run.minute > 0): continue
        time_str = next_run.strftime('%I:%M %p')
        night_notice = "\n\n🌙 <b>చంటి గారు, ఈరోజుకు ఆటోమేటిక్ పల్స్ రిపోర్ట్స్ పూర్తయ్యాయి. మళ్లీ రేపు ఉదయం 6:00 AM కి వస్తుంది సార్.</b>" if next_run.hour == 22 and next_run.minute == 0 else ""

        try:
            if next_run.hour == 6 and next_run.minute == 0:
                cutoff_time = next_run - timedelta(hours=8)
                intro_text = "(రాత్రి 10:00 PM నుండి ఉదయం 6:00 AM వరకు వచ్చిన కీలకమైన వార్తలు)"
                pulse_reports_store = []
            else:
                cutoff_time = next_run - timedelta(minutes=30)
                intro_text = "(గత 30 నిమిషాల అత్యంత కీలకమైన వార్తలు)"
            
            recent_news_for_ai = []
            news_lookup_dict = {} 
            for n in rss_news_store:
                if isinstance(n, dict) and n.get('time') >= cutoff_time and n.get('type') == "NORMAL":
                    eng_title = n.get('full_text', '').split("   ")[0]
                    recent_news_for_ai.append(f"ID: {len(recent_news_for_ai)} | Title: {eng_title}")
                    news_lookup_dict[str(len(recent_news_for_ai)-1)] = n

            if not recent_news_for_ai:
                no_news_msg = f"⚡ <b>🎯 30-MINUTES MARKET PULSE ({time_str})</b> ⚡\n📌 <b>మార్కెట్ అప్‌డేట్:</b> ఈ అరగంటలో కీలకమైన వార్తలు ఏవీ రాలేదు సార్.\n\n{night_notice}"
                bot.send_message(CHAT_ID, no_news_msg, parse_mode='HTML')
                if VIP_CHAT_ID: send_vip_voice_alert(no_news_msg, source_type="PULSE")
                continue

            ai_response = ask_groq_raw(f"Return ONLY comma-separated IDs of important news:\n" + "\n".join(recent_news_for_ai))
            recent_important_news = []
            
            if ai_response and ai_response.strip():
                important_ids = re.findall(r'\d+', ai_response)
                for news_id in important_ids:
                    if news_id in news_lookup_dict:
                        n = news_lookup_dict[news_id]
                        raw_title = n.get('full_text', '').split("   ")[0]
                        
                        # 🎯 [ఆప్షన్ 2 పక్కా లాజిక్] కేవలం మొదటి ఇంగ్లీష్ పదాన్ని (కంపెనీ/సబ్జెక్ట్ పేరు) మాత్రమే తీసుకుంటుంది సార్
                        subject_match = re.search(r'\b[a-zA-Z0-9\s\&]+', raw_title)
                        if subject_match:
                            full_subject = subject_match.group(0).strip()
                            # 💡 పెద్ద లైన్ కాకుండా మొదటి 2-3 పదాలు (కంపెనీ పేరు) మాత్రమే కట్ చేసి ఉంచుతుంది
                            words = full_subject.split()
                            subject_title = " ".join(words[:3]) if len(words) > 3 else full_subject
                        else:
                            subject_title = "Market Update"
                        
                        # 👑 చంటి గారి ఒరిజినల్ టెంప్లేట్ (పెద్ద ఇంగ్లీష్ లైన్ తీసేసి కేవలం షార్ట్ పేరు మాత్రమే పెట్టాను సార్)
                        news_block = (
                            f"<b>{subject_title}:-</b>\n"
                            f"  {safe_html_text(n.get('title', ''))}\n"
                            f"<b>సమ్మరీ:-</b>\n"
                            f"  {safe_html_text(n.get('desc', ''))}"
                        )
                        recent_important_news.append(news_block)

            if not recent_important_news:
                no_news_msg = f"⚡ <b>🎯 30-MINUTES MARKET PULSE ({time_str})</b> ⚡\n📌 <b>మార్కెట్ అప్‌డేట్:</b> కీలకమైన వార్తలు ఏవీ రాలేదు సార్.\n\n{night_notice}"
                bot.send_message(CHAT_ID, no_news_msg, parse_mode='HTML')
                if VIP_CHAT_ID: send_vip_voice_alert(no_news_msg, source_type="PULSE")
                continue

            recent_important_news = list(dict.fromkeys(recent_important_news))
            for block in recent_important_news: pulse_reports_store.append({"time": next_run, "block": block})

            # వెడల్పు పెంచే పొడవాటి గీతలు రాకుండా క్లీన్ డివైడర్ స్పేస్
            pulse_body = "\n\n🔹🔹🔹\n\n".join(recent_important_news)
            full_report_msg = f"⚡ <b>🎯 30-MINUTES MARKET PULSE ({time_str})</b> ⚡\n{intro_text}\n\n{pulse_body}{night_notice}"
            
            send_long_message(CHAT_ID, full_report_msg, parse_mode='HTML')
            if VIP_CHAT_ID: send_vip_voice_alert(full_report_msg, source_type="PULSE")
        except Exception as e: log(f"❌ Pulse Error: {e}", "ERROR")

def send_market_table():
    table_content = f"{'-' * 52}\n"
    table_content += f"{'Mkt':<14} {'Price':>9} {'+/-Pts':>8} {'%':>6} {'Trnd':>4}\n"
    table_content += f"{'-' * 52}\n"
    current_date = datetime.now(IST).date()
    
    for name, sym in symbols.items():
        price, prev_close = get_data(sym)
        if price and prev_close:
            diff = price - prev_close
            change = (diff / prev_close) * 100
            check_gap_alert(name, price, prev_close, current_date)
            trend = "📈" if change > 0.3 else ("📉" if change < -0.3 else "➖")
            status = is_market_open(name)
            short_name = name.split(' (')[0][:11]
            table_content += f"{status}{short_name:<12} {price:>9.1f} {diff:>8.1f} {change:>5.1f}% {trend:>2}\n"
    try: safe_send(f"📊 <b>Global Market Live</b>\n<pre>{table_content}</pre>")
    except Exception as e: print(e)

# ==========================================================
# ⚙️ QUEUE AND SECONDARY TASKS LOOPS
# ==========================================================
def ai_worker():
    while True:
        text, chat_id = ai_queue.get()
        try:
            res_text = safe_gemini(f"Explain this news in 6 lines Telugu: {text}")
            safe_send(f"🧠 <b>AI విశ్లేషణ:</b>\n{res_text}", chat_id=chat_id)
        except: pass
        ai_queue.task_done()
        time.sleep(10)

def main_loop():
    global last_reset_date
    while True:
        try:
            now_ist_str = datetime.now(IST).strftime("%H:%M")
            current_date = datetime.now(IST).date()
            if current_date > last_reset_date:
                sent_alerts.clear()
                sudden_move_sent.clear()
                gap_alert_sent.clear()
                collected_news.clear()
                last_sent_results.clear()
                last_reset_date = current_date

            for m_name, (o_time, _) in TIMINGS.items():
                alert_id = f"{m_name}_{current_date}"
                if now_ist_str == o_time and alert_id not in sent_alerts:
                    safe_send(f"🔔 <b>MARKET OPEN ALERT</b>\n\n🚀 {m_name} ప్రారంభమైంది! (IST: {o_time})")
                    sent_alerts[alert_id] = True 

            for f_url in news_feeds:
                feed = feedparser.parse(f_url)
                for e in feed.entries[:3]:
                    if e.title not in sent_news:
                        sent_news.add(e.title)
                        collected_news.append(e.title) 
                        if len(collected_news) > 30: collected_news.pop(0) 
                        translated = translate_to_telugu(e.title)
                        safe_send(f"🌍 <b>{translated}</b>\n\n🌐 {e.title}\n🔗 <a href='{e.link}'>పూర్తి వార్త</a>", disable_preview=True)
                        if any(k in e.title.lower() for k in ["fed", "war", "oil", "inflation", "cpi", "rate cut"]):
                            ai_queue.put((e.title, CHAT_ID)) 
        except Exception as e: print(f"Error in global loop: {e}")
        gc.collect() 
        time.sleep(60)

def calculate_historical_target_time(hour_input):
    now = datetime.now(IST)
    target = now.replace(hour=hour_input, minute=0, second=0, microsecond=0)
    if hour_input >= now.hour: target = target - timedelta(days=1)
    return target

# ==========================================================
# 🤖 TELEGRAM BOT COMMAND HANDLERS
# ==========================================================
@bot.message_handler(commands=['start'])
def cmd_start(message):
    safe_send("🚀 బాట్ రెడీ చంటి గారు! అన్ని ఫిల్టర్స్ లోడ్ అయ్యాయి.", chat_id=message.chat.id)

# ==========================================================
# 👑 చంటి గారి కోసం ప్రత్యేకమైన ఏఐ మోస్ట్ ఇంపార్టెంట్ పల్స్ హిస్టరీ కమాండ్ 🚀
# ==========================================================
@bot.message_handler(commands=['pulsehistory'])
def get_pulse_history(message):
    global pulse_reports_store
    try:
        now = datetime.now(IST)
        today_6am = now.replace(hour=6, minute=0, second=0, microsecond=0)
        filtered_blocks = [p for p in pulse_reports_store if p["time"] >= today_6am]
        
        if not filtered_blocks:
            bot.reply_to(message, "⏳ చంటి గారు, ఈరోజు ఉదయం 6:00 AM నుండి ఇప్పటివరకు ఎటువంటి కీలక మార్కెట్ వార్తలు రికార్డ్ అవ్వలేదు సార్.")
            return
            
        unique_blocks = list(dict.fromkeys([p["block"] for p in filtered_blocks]))
        bot.send_message(message.chat.id, "🔍 రోజంతటి పల్స్ హిస్టరీ నుండి అత్యంత ముఖ్యమైన వార్తలను ఏఐ (AI) విడదీస్తోంది, ఒక క్షణం సార్...")
        
        history_payload = ""
        for idx, block in enumerate(unique_blocks):
            clean_block = clean_html_tags(block).replace('\n', ' ')
            history_payload += f"INDEX: {idx} | {clean_block}\n"
            
        prompt = f"You are an expert chief investment officer (CIO) for a mega hedge fund. Review the following list of stock market pulse news recorded today. Pick ONLY the most critical, high-impact news items (such as massive global events, central bank rate decisions) that have maximum impact on Nifty/Bank Nifty. Return ONLY a comma-separated list of the INDEX numbers. Format: 0, 3\n\nTODAY'S PULSE LIST:\n{history_payload}"
        
        ai_response = ask_groq_raw(prompt)
        final_selected_blocks = []
        
        if ai_response and ai_response.strip():
            important_indexes = re.findall(r'\d+', ai_response)
            for index_str in important_indexes:
                idx = int(index_str)
                if 0 <= idx < len(unique_blocks): final_selected_blocks.append(unique_blocks[idx])
                    
        if not final_selected_blocks: final_selected_blocks = unique_blocks[:5]
            
        time_now_str = now.strftime('%I:%M %p')
        
        # 1. మొదటగా మెయిన్ హెడర్ ను ఒక సపరేట్ మెసేజ్ లా పంపుతాం సార్
        report_header = (
            f"⚡ <b>🎯 MOST IMPORTANT MARKET PULSE HISTORY</b> ⚡\n"
            f"📅 <b>సమయం:</b> ఉదయం 06:00 AM నుండి ఇప్పటివరకు ({time_now_str})\n"
            f"👑 <i>(ఈరోజు వచ్చిన వాటిలో అత్యంత కీలకమైన ఏఐ ఫિલ્టర్డ్ వార్తలు)</i>\n"
            f"──────────────────────"
        )
        safe_send(report_header, chat_id=message.chat.id)
        if VIP_CHAT_ID: safe_send(report_header, chat_id=VIP_CHAT_ID)
        
        # 2. 🔥 [🎯 సపరేట్ మెసేజ్ లాజిక్] ప్రతి ఇంపార్టెంట్ వార్తను విడివిడి మెసేజ్ గా పంపుతాము సార్
        for block in final_selected_blocks:
            safe_send(block, chat_id=message.chat.id)
            if VIP_CHAT_ID: safe_send(block, chat_id=VIP_CHAT_ID)
            time.sleep(0.5) # టెలిగ్రామ్ ఫ్లడ్ ఆపడానికి చిన్న గ్యాప్
            
        log("🚀 Super Important Historical Pulse List Sent via Separate Messages.")
    except Exception as e:
        log(f"❌ Pulse History Error: {e}", "ERROR")

# ==========================================================
# 👑 చంటి గారి కోసం ప్రత్యేకమైన అన్ని పల్స్ వార్తలు + ఏఐ టాప్ అలర్ట్స్ కమాండ్ 🚀
# ==========================================================
@bot.message_handler(commands=['allpulsehistory'])
def get_all_pulse_history(message):
    global pulse_reports_store
    try:
        now = datetime.now(IST)
        today_6am = now.replace(hour=6, minute=0, second=0, microsecond=0)
        filtered_blocks = [p for p in pulse_reports_store if p["time"] >= today_6am]
        
        if not filtered_blocks:
            bot.reply_to(message, "⏳ చంటి గారు, ఈరోజు ఉదయం 6:00 AM నుండి ఇప్పటివరకు ఎటువంటి మార్కెట్ పల్స్ వార్తలు రికార్డ్ అవ్వలేదు సార్.")
            return
            
        unique_blocks = list(dict.fromkeys([p["block"] for p in filtered_blocks]))
        time_now_str = now.strftime('%I:%M %p')
        
        # 1. మొత్తం వార్తల మెయిన్ హెడర్ సపరేట్ మెసేజ్
        report_header = (
            f"📋 <b>MARKET ALL PULSE HISTORY (మొత్తం వార్తలు)</b> 📋\n"
            f"📅 <b>సమయం:</b> ఉదయం 06:00 AM నుండి ఇప్పటివరకు ({time_now_str})\n"
            f"──────────────────────"
        )
        safe_send(report_header, chat_id=message.chat.id)
        if VIP_CHAT_ID: safe_send(report_header, chat_id=VIP_CHAT_ID)
        
        # 2. 🔥 అన్ని పల్స్ వార్తలను విడివిడి మెసేజ్ లుగా పంపుతాం
        for block in unique_blocks:
            safe_send(block, chat_id=message.chat.id)
            if VIP_CHAT_ID: safe_send(block, chat_id=VIP_CHAT_ID)
            time.sleep(0.3)
            
        # ఏఐ ఫిల్టరింగ్ ప్రాసెస్
        bot.send_message(message.chat.id, "🔍 ఇప్పుడు ఈ లిస్ట్ నుండి అతి ముఖ్యమైన వార్తలను ఏఐ విడదీస్తోంది...")
        
        history_payload = ""
        for idx, block in enumerate(unique_blocks):
            clean_block = clean_html_tags(block).replace('\n', ' ')
            history_payload += f"INDEX: {idx} | {clean_block}\n"
            
        prompt = f"You are an expert institutional financial analyst. Review the following list of stock market pulse news recorded today. Select ONLY the top absolute most critical, market-moving news items (max 5 items) that have the highest priority impact. Return ONLY a comma-separated list of the INDEX numbers. Format: 0, 2\n\nTODAY'S PULSE LIST:\n{history_payload}"
        
        ai_response = ask_groq_raw(prompt)
        selected_critical_blocks = []
        if ai_response and ai_response.strip():
            important_indexes = re.findall(r'\d+', ai_response)
            for index_str in important_indexes:
                idx = int(index_str)
                if 0 <= idx < len(unique_blocks): selected_critical_blocks.append(unique_blocks[idx])
                    
        if not selected_critical_blocks: selected_critical_blocks = unique_blocks[:2]
            
        # 3. అతి ముఖ్యమైన విభాగం హెడర్ సపరేట్ మెసేజ్
        critical_header = f"💥 <b>ఈరోజు వచ్చిన పల్స్ లిస్ట్‌లో అతి ముఖ్యమైనవి:</b> 💥\n──────────────────────"
        safe_send(critical_header, chat_id=message.chat.id)
        if VIP_CHAT_ID: safe_send(critical_header, chat_id=VIP_CHAT_ID)
        
        # 4. 🔥 అతి ముఖ్యమైన వార్తలను కూడా విడివిడి మెసేజ్ లుగా పంపుతాం సార్
        for block in selected_critical_blocks:
            safe_send(block, chat_id=message.chat.id)
            if VIP_CHAT_ID: safe_send(block, chat_id=VIP_CHAT_ID)
            time.sleep(0.5)
            
        log("🚀 Complete Pulse List with Critical Section Sent via Separate Messages.")
    except Exception as e:
        log(f"❌ All Pulse History AI Error: {e}", "ERROR")

@bot.message_handler(commands=['summary'])
def summary(message):
    normal_news = [n['full_text'] for n in rss_news_store if isinstance(n, dict) and n.get('type') == "NORMAL"]
    if not normal_news:
        bot.reply_to(message, "⚠️ విశ్లేషించడానికి Normal RSS వార్తలు లేవు.")
        return
    args = message.text.split()
    page = int(args[1]) if len(args) > 1 and args[1].isdigit() else 1
    per_page = 50
    total_pages = (len(normal_news) + per_page - 1) // per_page
    if page > total_pages: return

    sliced_news = list(reversed(normal_news))[(page - 1) * per_page : page * per_page]
    bot.send_message(CHAT_ID, f"🔍 AI విశ్లేషణ జరుగుతోంది - పేజీ: {page}/{total_pages}...")
    response_text = ask_gemini_raw(f"Analyze each news separately and organize into 4 sections in Telugu. No markdown.\nDATA:\n" + "\n".join(sliced_news))
    if response_text:
        send_long_message(CHAT_ID, f"📊 <b>AI విశ్లేషణ (Normal RSS) - పేజీ: {page}/{total_pages}</b>\n\n" + safe_html_text(response_text), parse_mode='HTML')

@bot.message_handler(commands=['globalsummary'])
def global_summary(message):
    safe_send("⏳ గ్లోబల్ వార్తలను విశ్లేషిస్తున్నాను...", chat_id=message.chat.id)
    if not collected_news:
        safe_send("వార్తలు లేవు.", chat_id=message.chat.id)
        return
    res_text = safe_gemini(f"క్రింది సమాచారాన్ని విశ్లేషించి, స్పష్టమైన తెలుగులో పూర్తి గ్లోబల్ మార్కెట్ సమరీ ఇవ్వండి:\n {' '.join(collected_news[-10:])}")
    safe_send(f"📊 <b>గ్లోబల్ మార్కెట్ రిపోర్ట్:</b>\n\n{res_text}", chat_id=message.chat.id)

@bot.message_handler(commands=['summaryred'])
def redbox_summary(message):
    args = message.text.split()
    hour = int(args[1]) if len(args) > 1 and args[1].isdigit() else 6
    target_time = calculate_historical_target_time(hour)
    filtered_news = [f"Title: {n['title']}" for n in rss_news_store if isinstance(n, dict) and n.get('source') == "Redbox X" and n.get('time') >= target_time]

    if not filtered_news:
        bot.reply_to(message, f"⚠️ {hour}:00 నుండి ఎటువంటి Redbox వార్తలు లేవు సార్.")
        return

    bot.send_message(message.chat.id, f"🚩 Redbox గ్లోబల్ వార్తలను AI విశ్లేషిస్తోంది...")
    prompt = f"You are a macro trader. Process corporate flashes, insights, visual gap in Telugu format strictly. DATA:\n" + "\n".join(filtered_news[-100:])
    response_text = ask_gemini_raw(prompt)
    if response_text:
        send_long_message(message.chat.id, f"🚩 <b>Smart AI Insights (ONLY REDBOX)</b>\n\n" + response_text, parse_mode='HTML')

@bot.message_handler(commands=['today', 'events'])
def handle_calendar_commands(message):
    days = 1 if 'today' in message.text else 7
    safe_send(fetch_economic_calendar(days), chat_id=message.chat.id)

# ==========================================================
# ⏱️ చంటి గారి కోసం టైమ్ బట్టి వార్తలను విడివిడి మెసేజ్‌లుగా పంపే లాజిక్ 🚀
# ==========================================================
@bot.message_handler(commands=['get', 'getred', 'getx'])
def get_news_by_time(message):
    args = message.text.split()
    if len(args) < 2 or not args[1].isdigit(): return
    hour = int(args[1])
    target_time = calculate_historical_target_time(hour)
    
    if 'getred' in message.text:
        filtered = [n for n in rss_news_store if isinstance(n, dict) and n.get('source') == "Redbox X" and n.get('time') >= target_time]
        
        # 1. మెయిన్ హెడర్ సపరేట్ మెసేజ్ లా వెళ్తుంది సార్
        report_header = f"🚩 <b>Redbox ({target_time.strftime('%H:%M')} నుండి వచ్చిన మొత్తం వార్తలు):</b>\n──────────────────────"
        safe_send(report_header, chat_id=message.chat.id)
        
        if not filtered:
            safe_send("⏳ ఈ సమయం నుండి ఎటువంటి Redbox వార్తలు లేవు సార్.", chat_id=message.chat.id)
            return
            
        # 2. 🔥 ప్రతి రెడ్‌బాక్స్ వార్త విడివిడి మెసేజ్ బబుల్ లాగా వస్తుంది సార్
        for i, n in enumerate(filtered, 1):
            msg_block = f"🚩 <b>News #{i}</b>\n\n{safe_html_text(n['title'])}"
            safe_send(msg_block, chat_id=message.chat.id)
            time.sleep(0.3) # టెలిగ్రామ్ ఫ్లడ్ కంట్రోల్ గ్యాప్
            
    elif 'getx' in message.text:
        filtered = [n for n in rss_news_store if isinstance(n, dict) and n.get('type') == "X" and n.get('source') != "Redbox X" and n.get('time') >= target_time]
        
        report_header = f"🐦 <b>X RSS ({target_time.strftime('%H:%M')} నుండి వచ్చిన మొత్తం వార్తలు):</b>\n──────────────────────"
        safe_send(report_header, chat_id=message.chat.id)
        
        if not filtered:
            safe_send("⏳ ఈ సమయం నుండి ఎటువంటి X వార్తలు లేవు సార్.", chat_id=message.chat.id)
            return
            
        # 🐦 X వార్తలను కూడా విడివిడిగా పంపుతాం సార్
        for i, n in enumerate(filtered, 1):
            msg_block = f"🐦 <b>Update #{i}</b> ({n['source']})\n\n{safe_html_text(n['title'])}"
            safe_send(msg_block, chat_id=message.chat.id)
            time.sleep(0.3)
            
    else:
        filtered = [n for n in rss_news_store if isinstance(n, dict) and n.get('type') == "NORMAL" and n.get('time') >= target_time]
        
        report_header = f"🕒 <b>Normal RSS ({target_time.strftime('%H:%M')} నుండి వచ్చిన మొత్తం వార్తలు):</b>\n──────────────────────"
        safe_send(report_header, chat_id=message.chat.id)
        
        if not filtered:
            safe_send("⏳ ఈ సమయం నుండి ఎటువంటి నార్మల్ వార్తలు లేవు సార్.", chat_id=message.chat.id)
            return
            
        # 🕒 నార్మల్ ఆర్ఎస్ఎస్ వార్తలను కూడా విడివిడిగా పంపుతాం సార్
        for i, n in enumerate(filtered, 1):
            msg_block = f"🕒 <b>News #{i}</b>\n\n<b>{safe_html_text(n['title'])}</b>"
            safe_send(msg_block, chat_id=message.chat.id)
            time.sleep(0.3)
            
    log(f"🚀 News by time sent via separate messages successfully.")
    
# ==========================================================
# 📋 చంటి గారి టెలిగ్రామ్ కమాండ్స్ మెనూ టెక్స్ట్ (అప్‌డేటెడ్ 🚀)
# ==========================================================
def get_commands_list_text():
    return ("╔════════════════════════╗\n"
            "    🤖  <b>MARKET BOT COMMANDS</b>  📊\n"
            "╚════════════════════════╝\n\n"
            "🧠 <b>AI SMART SUMMARIES</b>\n"
            "🔹 <code>/summary [page]</code>\n"
            "🔹 <code>/globalsummary</code> (Global Market)\n"
            "🔹 <code>/summaryred [hour]</code>\n"
            "🌟 <code>/pulsehistory</code> (కేవలం అత్యంత ముఖ్యమైన వార్తలు)\n"
            "🌟 <code>/allpulsehistory</code> (అన్ని వార్తలు + అతి ముఖ్యమైనవి 🚀)\n\n"  # 👈 ఇక్కడ మెనూలో యాడ్ చేశాను సార్!
            "📅 <b>ECONOMIC CALENDARS</b>\n"
            "🔹 <code>/today</code>\n"
            "🔹 <code>/events</code>\n\n"
            "⏱ <b>FETCH NEWS BY HOUR</b>\n"
            "🔸 <code>/get [hour]</code>\n"
            "🔸 <code>/getx [hour]</code>\n"
            "🔸 <code>/getred [hour]</code>\n"
            "──────────────────────\n"
            "📌 <i>చంటి గారు, కమాండ్ కాపీ చేయడానికి Tap చేయండి!</i>")

@bot.message_handler(commands=['list'])
def list_commands(message): safe_send(get_commands_list_text(), chat_id=message.chat.id)

# ==========================================================
# ⏱️ BACKGROUND ALERTS & WEB SERVER (టైమింగ్స్ మార్చబడినవి 🚀)
# ==========================================================
def hourly_command_alerts_loop():
    while True:
        now = datetime.now(IST)
        # 🎯 చంటి గారు, కమాండ్ లిస్ట్ అలర్ట్ ప్రతి గంటా 10 నిమిషాలకు వచ్చేలా మార్చాను (ఉదా: 8:10, 9:10, 10:10)
        if now.minute < 10:
            next_run = now.replace(minute=10, second=0, microsecond=0)
        else:
            next_run = (now + timedelta(hours=1)).replace(minute=10, second=0, microsecond=0)
            
        time.sleep((next_run - now).total_seconds())
        send_long_message(CHAT_ID, get_commands_list_text(), parse_mode='HTML')

scheduler = BackgroundScheduler(timezone="Asia/Kolkata")

# 🎯 చంటి గారు, రోజువారీ ఎకనామిక్ క్యాలెండర్ ఉదయం 8:00 AM నుండి "ఉดయం 7:15 AM" కి మార్చబడింది సార్!
scheduler.add_job(
    lambda: safe_send(f"☀️ <b>నేటి ముఖ్యమైన ఆర్థిక వార్తలు (Today Events):</b>\n\n{fetch_economic_calendar(1)}"), 
    'cron', 
    hour=7, 
    minute=15
)

# 🎯 చంటి గారు, వారపు ఆర్థిక క్యాలెండర్ ఆదివారం ఉదయం 9:00 నుండి "ఉదయం 9:20 AM" కి మార్చబడింది సార్!
scheduler.add_job(
    lambda: safe_send(f"📅 <b>వారపు ఆర్థిక క్యాలెండర్:</b>\n\n{fetch_economic_calendar(7)}"), 
    'cron', 
    day_of_week='sun', 
    hour=9, 
    minute=20
)

# మార్కెట్ టేబుల్ మరియు లైవ్ అప్‌డేట్స్ ఇంటర్వల్స్
scheduler.add_job(send_market_table, 'interval', minutes=10)
scheduler.add_job(check_for_live_updates, 'interval', minutes=5)
scheduler.start()

app = Flask('')
@app.route('/')
def home(): return "Bot is running perfectly!"

def run_server():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)
    
# ==========================================================
# 🏁 MAIN EXECUTION EXECUTOR
# ==========================================================
if __name__ == "__main__":
    log("🚀 Starting Combined Master Market Bot...")
    try: safe_send("✅ చంటి గారు, కంబైన్డ్ మాస్టర్ బాట్ విజయవంతంగా ప్రారంభమైంది!")
    except: pass

    Thread(target=run_server).start()
    Thread(target=ai_worker, daemon=True).start()
    Thread(target=main_loop, daemon=True).start()
    Thread(target=fetch_normal_rss, daemon=True).start()
    Thread(target=fetch_x_rss, daemon=True).start()
    Thread(target=hourly_command_alerts_loop, daemon=True).start()
    Thread(target=half_hourly_market_pulse_loop, daemon=True).start()
    
    while True:
        try: bot.infinity_polling(timeout=90, long_polling_timeout=15, skip_pending=True)
        except Exception as e:
            log(f"⚠️ Connection lost, reconnecting in 10s: {e}", "WARNING")
            time.sleep(10)
