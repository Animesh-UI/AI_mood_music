from flask import Flask, render_template, request, jsonify
import sqlite3
from datetime import datetime, timedelta
import pandas as pd
import os
from groq import Groq
from dotenv import load_dotenv
import urllib.parse

# ---------------- LOAD ENV ----------------
load_dotenv()

app = Flask(__name__)

# ---------------- CONFIG ----------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

client = Groq(api_key=GROQ_API_KEY)

# ---------------- DATABASE ----------------
def init_db():
    conn = sqlite3.connect("mood_data.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS moods
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  text TEXT,
                  mood TEXT,
                  date TEXT)''')
    conn.commit()
    conn.close()

init_db()

# ---------------- SAFE GROQ ----------------
def safe_groq_call(prompt):
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print("Groq Error:", e)
        return "AI service temporarily unavailable"

# ---------------- MOOD ----------------
def detect_mood_ai(text):
    prompt = f"""
    Classify mood into ONE word:
    Happy, Sad, Stressed, Calm.

    Text: "{text}"
    """

    result = safe_groq_call(prompt)

    for mood in ["Happy", "Sad", "Stressed", "Calm"]:
        if mood.lower() in result.lower():
            return mood

    return "Calm"

# ---------------- LINK GENERATOR ----------------
def generate_links(song):
    query = urllib.parse.quote(song)
    youtube = f"https://www.youtube.com/results?search_query={query}"
    spotify = f"https://open.spotify.com/search/{query}"
    return youtube, spotify

# ---------------- MUSIC ----------------
def recommend_music_ai(mood, text):
    prompt = f"""
    User mood: {mood}
    User text: {text}

    Recommend songs:

    Hindi:
    - song - artist

    Punjabi:
    - song - artist

    English:
    - song - artist
    """

    ai_response = safe_groq_call(prompt)

    lines = ai_response.split("\n")
    result = ""

    for line in lines:
        line = line.strip()

        if line.endswith(":"):
            result += f"<br><b>{line}</b><br>"

        elif "-" in line:
            song = line.replace("-", "").strip()
            yt, sp = generate_links(song)

            result += f"""
            • {song} <br>
            <a href="{yt}" target="_blank">▶ YouTube</a> |
            <a href="{sp}" target="_blank">🎧 Spotify</a><br><br>
            """

    return result

# ---------------- SAVE ----------------
def save_mood(text, mood):
    conn = sqlite3.connect("mood_data.db")
    c = conn.cursor()
    c.execute("INSERT INTO moods (text, mood, date) VALUES (?, ?, ?)",
              (text, mood, datetime.now().strftime("%Y-%m-%d")))
    conn.commit()
    conn.close()

# ---------------- WEEKLY ----------------
def weekly_analysis_ai():
    conn = sqlite3.connect("mood_data.db")
    df = pd.read_sql_query("SELECT * FROM moods", conn)

    if df.empty:
        return {"error": "No data available"}

    df['date'] = pd.to_datetime(df['date'])
    df = df[df['date'] >= datetime.now() - timedelta(days=7)]

    if df.empty:
        return {"error": "No recent data"}

    mood_counts = df['mood'].value_counts().to_dict()

    df['day'] = df['date'].dt.strftime('%a')
    trend = df.groupby(['day','mood']).size().unstack(fill_value=0)

    days = ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']
    trend = trend.reindex(days, fill_value=0)

    trend_data = {
        "days": trend.index.tolist(),
        "data": trend.to_dict(orient='list')
    }

    dominant = max(mood_counts, key=mood_counts.get)

    summary = df[['mood','date']].to_string(index=False)

    prompt = f"""
    Analyze weekly mood.

    Format:

    **Emotional Pattern:**
    ...

    **Behavior Insight:**
    ...

    **Suggestions:**
    1.
    2.

    Data:
    {summary}
    """

    report = safe_groq_call(prompt)

    return {
        "report": report,
        "mood_counts": mood_counts,
        "trend_data": trend_data,
        "dominant_mood": dominant
    }

# ---------------- ROUTES ----------------
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/analyze", methods=["POST"])
def analyze():
    text = request.form.get("text")

    mood = detect_mood_ai(text)
    music = recommend_music_ai(mood, text)

    save_mood(text, mood)

    return jsonify({"mood": mood, "music": music})

@app.route("/weekly")
def weekly():
    return jsonify(weekly_analysis_ai())

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)
