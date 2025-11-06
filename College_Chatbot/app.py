from flask import Flask, render_template, request, session, redirect, url_for, flash, jsonify
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
import requests
from datetime import datetime
import os
from dotenv import load_dotenv
import random
import re
from difflib import SequenceMatcher

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')

OLLAMA_API_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.2:1b"

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv('MYSQL_HOST', 'localhost'),
        user=os.getenv('MYSQL_USER', 'root'),
        password=os.getenv('MYSQL_PASSWORD', 'Dregg@8765'),
        database=os.getenv('MYSQL_DATABASE', 'college_chatbot')
    )

def find_closest_match(search_term, items, threshold=0.7):
    """Find closest matching item even if there's a typo"""
    if not search_term or not items:
        return None, 0
    
    best_match = None
    best_score = threshold
    
    for item in items:
        score = SequenceMatcher(None, search_term.lower(), item.lower()).ratio()
        if score > best_score:
            best_score = score
            best_match = item
    
    return best_match, best_score

def extract_field_request(question):
    """Extract if user is asking for a specific field"""
    question_lower = question.lower()
    
    field_patterns = {
        'domains': ['domains', 'domain', 'what domain', 'which domain'],
        'location': ['location', 'where', 'address'],
        'capacity': ['capacity', 'how many', 'students'],
        'features': ['features', 'facilities'],
        'cuisine': ['cuisine', 'food type'],
        'rating': ['rating', 'score'],
        'brief': ['about', 'description', 'what is', 'tell me'],
        'timing': ['timing', 'time', 'when', 'schedule', 'class time'],
        'room': ['room', 'classroom', 'where class'],
    }
    
    for field, keywords in field_patterns.items():
        for keyword in keywords:
            if keyword in question_lower:
                return field
    
    return None

def call_ollama(prompt, temperature=0.7, max_tokens=300):
    """Call Ollama API and get response"""
    try:
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "temperature": temperature,
            "options": {"num_predict": max_tokens}
        }
        
        response = requests.post(OLLAMA_API_URL, json=payload, timeout=60)
        
        if response.status_code == 200:
            result = response.json()
            answer = result.get('response', '').strip()
            return answer if answer and len(answer) > 5 else None
        else:
            return None
            
    except Exception as e:
        print(f"Ollama error: {str(e)}")
        return None

def extract_search_term(question):
    """Extract what specific item the student is asking about"""
    question_lower = question.lower()
    
    # ===== CLUB PATTERNS =====
    if any(word in question_lower for word in ['club', 'society']):
        patterns = [
            r'about\s+([a-z0-9\-\s]+?)(?:\s+club)',
            r'club[s]?\s+([a-z0-9\-\s]+)',
            r'tell me about\s+([a-z0-9\-\s]+)',
            r'domain[s]?\s+of\s+([a-z0-9\-\s]+)',
            r'([a-z0-9\-\s]+)\s+club[s]?',
        ]
        for pattern in patterns:
            match = re.search(pattern, question_lower)
            if match:
                term = match.group(1).strip().lower()
                if term and term not in ['club', 'clubs', 'society', 'societies', 'domain', 'domains']:
                    return ('club', term)
        return ('club', None)
    
    # ===== SCHEDULE PATTERNS =====
    elif any(word in question_lower for word in ['schedule', 'class', 'timetable', 'timing']):
        if any(word in question_lower for word in ['today', "today's", 'current']):
            return ('schedule', 'today')
        
        days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
        for day in days:
            if day in question_lower:
                return ('schedule', day)
        
        return ('schedule', None)
    
    # ===== RESTAURANT PATTERNS =====
    elif any(word in question_lower for word in ['restaurant', 'food', 'eat', 'cafe']):
        patterns = [
            r'about\s+([a-z0-9\-\s]+?)(?:\s+restaurant)',
            r'restaurant[s]?\s+([a-z0-9\-\s]+)',
            r'tell me about\s+([a-z0-9\-\s]+)',
            r'location\s+of\s+([a-z0-9\-\s]+)',
            r'([a-z0-9\-\s]+)\s+restaurant[s]?',
        ]
        for pattern in patterns:
            match = re.search(pattern, question_lower)
            if match:
                term = match.group(1).strip().lower()
                if term and term not in ['restaurant', 'restaurants', 'food', 'eat', 'near', 'kiet']:
                    return ('restaurant', term)
        return ('restaurant', None)
    
    # ===== HOSTEL PATTERNS =====
    elif any(word in question_lower for word in ['hostel', 'accommodation', 'room', 'pg']):
        patterns = [
            r'about\s+([a-z0-9\-\s]+?)(?:\s+hostel)',
            r'hostel[s]?\s+([a-z0-9\-\s]+)',
            r'tell me about\s+([a-z0-9\-\s]+)',
            r'capacity\s+of\s+([a-z0-9\-\s]+)',
            r'([a-z0-9\-\s]+)\s+hostel[s]?',
        ]
        for pattern in patterns:
            match = re.search(pattern, question_lower)
            if match:
                term = match.group(1).strip().lower()
                if term and term not in ['hostel', 'hostels', 'accommodation', 'room', 'pg', 'near', 'kiet']:
                    return ('hostel', term)
        return ('hostel', None)
    
    # ===== GYM PATTERNS =====
    elif any(word in question_lower for word in ['gym', 'fitness', 'workout']):
        patterns = [
            r'about\s+([a-z0-9\-\s]+?)(?:\s+gym)',
            r'gym[s]?\s+([a-z0-9\-\s]+)',
            r'tell me about\s+([a-z0-9\-\s]+)',
            r'features\s+of\s+([a-z0-9\-\s]+)',
            r'([a-z0-9\-\s]+)\s+gym[s]?',
        ]
        for pattern in patterns:
            match = re.search(pattern, question_lower)
            if match:
                term = match.group(1).strip().lower()
                if term and term not in ['gym', 'gyms', 'fitness', 'workout', 'near', 'kiet']:
                    return ('gym', term)
        return ('gym', None)
    
    # ===== MARKET/LOCAL PLACES PATTERNS =====
    elif any(word in question_lower for word in ['market', 'shops', 'shopping', 'places', 'where to']):
        patterns = [
            r'about\s+([a-z0-9\-\s]+?)(?:\s+market)',
            r'market[s]?\s+([a-z0-9\-\s]+)',
            r'tell me about\s+([a-z0-9\-\s]+)',
            r'([a-z0-9\-\s]+)\s+market[s]?',
        ]
        for pattern in patterns:
            match = re.search(pattern, question_lower)
            if match:
                term = match.group(1).strip().lower()
                if term and term not in ['market', 'markets', 'shopping', 'shops', 'near', 'kiet']:
                    return ('market', term)
        return ('market', None)
    
    return (None, None)

def get_college_data(user_branch=None):
    """Fetch college info - returns structured data"""
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    data = {
        'schedules': [],
        'restaurants': [],
        'hostels': [],
        'gyms': [],
        'clubs': []
    }

    if user_branch:
        cursor.execute("SELECT * FROM schedule WHERE branch = %s ORDER BY day, time", (user_branch,))
    else:
        cursor.execute("SELECT * FROM schedule ORDER BY day, time")
    data['schedules'] = cursor.fetchall()

    cursor.execute("SELECT * FROM restaurants ORDER BY rating DESC")
    data['restaurants'] = cursor.fetchall()

    cursor.execute("SELECT * FROM hostels ORDER BY name")
    data['hostels'] = cursor.fetchall()

    cursor.execute("SELECT * FROM gyms ORDER BY name")
    data['gyms'] = cursor.fetchall()

    cursor.execute("SELECT * FROM clubs ORDER BY name")
    data['clubs'] = cursor.fetchall()

    cursor.close()
    db.close()
    return data

def get_answer_from_database(question, user_branch=None, user_id=None):
    """Smart filtering with field extraction"""
    
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    
    # Get user's branch if not provided
    if user_id and not user_branch:
        cursor.execute("SELECT branch FROM users WHERE id = %s", (user_id,))
        user_data = cursor.fetchone()
        user_branch = user_data['branch'] if user_data else 'CSE'
    
    field_request = extract_field_request(question)
    search_type, search_term = extract_search_term(question)
    
    # ===== CLUBS QUERY =====
    if search_type == 'club':
        if search_term:
            cursor.execute("SELECT * FROM clubs WHERE LOWER(name) LIKE %s", (f"%{search_term}%",))
            clubs = cursor.fetchall()
            
            if not clubs:
                cursor.execute("SELECT name FROM clubs")
                all_club_names = [row['name'] for row in cursor.fetchall()]
                corrected_name, score = find_closest_match(search_term, all_club_names, threshold=0.7)
                
                if corrected_name and score > 0.7:
                    cursor.execute("SELECT * FROM clubs WHERE LOWER(name) = %s", (corrected_name.lower(),))
                    clubs = cursor.fetchall()
            
            if clubs:
                club = clubs[0]
                
                if field_request == 'domains':
                    response = f"🎭 **{club['name']} - Domains**\n\n🎯 **{club['domains']}**"
                elif field_request == 'brief':
                    response = f"🎭 **{club['name']}**\n\n📝 {club['brief_intro']}"
                else:
                    response = f"🎭 **{club['name']}**\n\n📝 {club['brief_intro']}\n\n🎯 **Domains:** {club['domains']}\n\nJoin today!"
                
                cursor.close()
                db.close()
                return ('club', response)
        
        cursor.execute("SELECT * FROM clubs ORDER BY name")
        clubs = cursor.fetchall()
        
        if clubs:
            response = "🎭 **Student Clubs & Activities**\n\nHere are all available clubs:\n\n"
            for c in clubs:
                response += f"• **{c['name']}**\n  📝 {c['brief_intro']}\n  🎯 Domains: {c['domains']}\n\n"
            cursor.close()
            db.close()
            return ('club', response)
    
    # ===== SCHEDULE QUERY =====
    elif search_type == 'schedule':
        if search_term == 'today':
            today_day = datetime.now().strftime("%A")
            cursor.execute("SELECT * FROM schedule WHERE LOWER(day) = %s AND branch = %s ORDER BY time", (today_day.lower(), user_branch))
            classes = cursor.fetchall()
            
            if classes:
                response = f"📚 **Today's Schedule ({today_day})**\n\nBranch: **{user_branch}**\n\n"
                current_time = datetime.now().strftime("%H:%M")
                
                for cls in classes:
                    start_time = cls['time'].split('-')[0]
                    end_time = cls['time'].split('-')[1]
                    
                    if start_time <= current_time <= end_time:
                        response += f"🔴 **RUNNING NOW** ➜ "
                    
                    response += f"**{cls['course']}**\n"
                    response += f"  ⏰ {cls['time']} | 📍 {cls['room']}\n\n"
                
                cursor.close()
                db.close()
                return ('schedule', response)
            else:
                cursor.close()
                db.close()
                return ('schedule', f"📚 **Today's Classes**\n\nNo classes today ({today_day})! 🎉")
        
        elif search_term:
            day_name = search_term.capitalize()
            cursor.execute("SELECT * FROM schedule WHERE LOWER(day) = %s AND branch = %s ORDER BY time", (search_term, user_branch))
            classes = cursor.fetchall()
            
            if classes:
                response = f"📚 **Your {day_name} Schedule**\n\nBranch: **{user_branch}**\n\n"
                current_time = datetime.now().strftime("%H:%M")
                
                for cls in classes:
                    start_time = cls['time'].split('-')[0]
                    end_time = cls['time'].split('-')[1]
                    
                    if start_time <= current_time <= end_time:
                        response += f"🔴 **RUNNING NOW** ➜ "
                    
                    response += f"**{cls['course']}**\n"
                    response += f"  ⏰ {cls['time']} | 📍 {cls['room']}\n\n"
                
                cursor.close()
                db.close()
                return ('schedule', response)
            else:
                cursor.close()
                db.close()
                return ('schedule', f"📚 **No Classes on {day_name}**\n\nGreat day to relax! 🎉")
        
        else:
            cursor.execute("SELECT * FROM schedule WHERE branch = %s ORDER BY FIELD(day, 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'), time", (user_branch,))
            all_classes = cursor.fetchall()
            
            if all_classes:
                response = "📚 **Your Full Weekly Schedule**\n\n"
                
                current_day = None
                for cls in all_classes:
                    if cls['day'] != current_day:
                        current_day = cls['day']
                        response += f"\n**📅 {current_day}**\n"
                    
                    response += f"  • {cls['course']} ({cls['time']}) - Room {cls['room']}\n"
                
                cursor.close()
                db.close()
                return ('schedule', response)
    
    # ===== RESTAURANT QUERY =====
    elif search_type == 'restaurant':
        if search_term:
            cursor.execute("SELECT * FROM restaurants WHERE LOWER(name) LIKE %s", (f"%{search_term}%",))
            restaurants = cursor.fetchall()
            
            if not restaurants:
                cursor.execute("SELECT name FROM restaurants")
                all_names = [row['name'] for row in cursor.fetchall()]
                corrected_name, score = find_closest_match(search_term, all_names, threshold=0.7)
                
                if corrected_name and score > 0.7:
                    cursor.execute("SELECT * FROM restaurants WHERE LOWER(name) = %s", (corrected_name.lower(),))
                    restaurants = cursor.fetchall()
            
            if restaurants:
                r = restaurants[0]
                
                if field_request == 'location':
                    response = f"🍽️ **{r['name']} - Location**\n\n📍 **{r['address']}**"
                elif field_request == 'cuisine':
                    response = f"🍽️ **{r['name']} - Cuisine**\n\n🍜 **{r['cuisine']}**"
                elif field_request == 'rating':
                    response = f"🍽️ **{r['name']} - Rating**\n\n⭐ **{r['rating']}/5**"
                else:
                    response = f"🍽️ **{r['name']}**\n\n🍜 Cuisine: {r['cuisine']}\n📍 Location: {r['address']}\n⭐ Rating: {r['rating']}/5"
                
                cursor.close()
                db.close()
                return ('restaurant', response)
        
        cursor.execute("SELECT * FROM restaurants ORDER BY rating DESC")
        restaurants = cursor.fetchall()
        
        if restaurants:
            response = "🍽️ **Restaurants Near KIET**\n\n"
            for r in restaurants:
                response += f"• **{r['name']}**\n  🍜 {r['cuisine']}\n  📍 {r['address']}\n  ⭐ {r['rating']}/5\n\n"
            cursor.close()
            db.close()
            return ('restaurant', response)
    
    # ===== HOSTEL QUERY =====
    elif search_type == 'hostel':
        if search_term:
            cursor.execute("SELECT * FROM hostels WHERE LOWER(name) LIKE %s", (f"%{search_term}%",))
            hostels = cursor.fetchall()
            
            if not hostels:
                cursor.execute("SELECT name FROM hostels")
                all_names = [row['name'] for row in cursor.fetchall()]
                corrected_name, score = find_closest_match(search_term, all_names, threshold=0.7)
                
                if corrected_name and score > 0.7:
                    cursor.execute("SELECT * FROM hostels WHERE LOWER(name) = %s", (corrected_name.lower(),))
                    hostels = cursor.fetchall()
            
            if hostels:
                h = hostels[0]
                
                if field_request == 'location':
                    response = f"🏠 **{h['name']} - Location**\n\n📍 **{h['address']}**"
                elif field_request == 'capacity':
                    response = f"🏠 **{h['name']} - Capacity**\n\n👥 **{h['capacity']} students**"
                else:
                    response = f"🏠 **{h['name']}**\n\n📍 Location: {h['address']}\n👥 Capacity: {h['capacity']} students"
                
                cursor.close()
                db.close()
                return ('hostel', response)
        
        cursor.execute("SELECT * FROM hostels ORDER BY name")
        hostels = cursor.fetchall()
        
        if hostels:
            response = "🏠 **Hostels Near KIET**\n\n"
            for h in hostels:
                response += f"• **{h['name']}**\n  📍 {h['address']}\n  👥 Capacity: {h['capacity']} students\n\n"
            cursor.close()
            db.close()
            return ('hostel', response)
    
    # ===== GYM QUERY =====
    elif search_type == 'gym':
        if search_term:
            cursor.execute("SELECT * FROM gyms WHERE LOWER(name) LIKE %s", (f"%{search_term}%",))
            gyms = cursor.fetchall()
            
            if not gyms:
                cursor.execute("SELECT name FROM gyms")
                all_names = [row['name'] for row in cursor.fetchall()]
                corrected_name, score = find_closest_match(search_term, all_names, threshold=0.7)
                
                if corrected_name and score > 0.7:
                    cursor.execute("SELECT * FROM gyms WHERE LOWER(name) = %s", (corrected_name.lower(),))
                    gyms = cursor.fetchall()
            
            if gyms:
                g = gyms[0]
                
                if field_request == 'location':
                    response = f"💪 **{g['name']} - Location**\n\n📍 **{g['address']}**"
                elif field_request == 'features':
                    response = f"💪 **{g['name']} - Features**\n\n✨ **{g['features']}**"
                else:
                    response = f"💪 **{g['name']}**\n\n📍 Location: {g['address']}\n✨ Features: {g['features']}"
                
                cursor.close()
                db.close()
                return ('gym', response)
        
        cursor.execute("SELECT * FROM gyms ORDER BY name")
        gyms = cursor.fetchall()
        
        if gyms:
            response = "💪 **Gyms Near KIET**\n\n"
            for g in gyms:
                response += f"• **{g['name']}**\n  📍 {g['address']}\n  ✨ {g['features']}\n\n"
            cursor.close()
            db.close()
            return ('gym', response)
    
    # ===== MARKET/LOCAL PLACES QUERY =====
    elif search_type == 'market':
        if search_term:
            cursor.execute("SELECT * FROM local_places WHERE LOWER(name) LIKE %s", (f"%{search_term}%",))
            places = cursor.fetchall()
            
            if places:
                p = places[0]
                response = f"📍 **{p['name']}**\n\n📌 Category: {p['category']}\n\n📝 {p['description']}"
                cursor.close()
                db.close()
                return ('market', response)
        
        cursor.execute("SELECT * FROM local_places ORDER BY category, name")
        places = cursor.fetchall()
        
        if places:
            response = "📍 **Markets & Shopping Hubs Near KIET**\n\n"
            
            current_category = None
            for p in places:
                if p['category'] != current_category:
                    current_category = p['category']
                    response += f"\n**🛍️ {current_category}**\n"
                
                response += f"• **{p['name']}**\n  📝 {p['description']}\n\n"
            
            cursor.close()
            db.close()
            return ('market', response)
    
    # ===== NO MATCH - USE OLLAMA =====
    cursor.close()
    db.close()
    
    system_context = f"""You are a helpful college assistant for KIET Gaziabad.

Student asked: "{question}"

Provide a friendly, concise answer (2-4 sentences). Be helpful and supportive."""
    
    ai_response = call_ollama(system_context, temperature=0.7, max_tokens=200)
    
    if ai_response:
        return ('general', ai_response)
    
    return ('general', f"""I'd love to help with your question! 

For specific college information, I can help with:
• 📚 **Schedule** - Ask about classes for any day
• 🎭 **Clubs** - Ask about specific clubs or their domains
• 🍽️ **Food** - Ask about restaurants
• 🏠 **Hostels** - Ask about accommodation
• 💪 **Gyms** - Ask about fitness facilities
• 📍 **Markets** - Ask about shopping & markets

Feel free to ask me anything! 🎓""")

# ===== ALL ROUTES REMAIN THE SAME =====

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        login_type = request.form.get('login_type')
        
        if login_type == 'student':
            college_id = request.form.get('college_id')
            password = request.form.get('password')
            db = get_db_connection()
            cursor = db.cursor(dictionary=True)
            cursor.execute("SELECT * FROM users WHERE college_id = %s", (college_id,))
            user = cursor.fetchone()
            cursor.close()
            db.close()
            
            if user and check_password_hash(user['password_hash'], password):
                session['user_id'] = user['id']
                session['user_name'] = user['name']
                session['user_branch'] = user.get('branch', 'CSE')
                session['user_type'] = 'student'
                return redirect(url_for('chat'))
            else:
                flash('Invalid college ID or password', 'error')
                
        elif login_type == 'moderator':
            mod_id = request.form.get('mod_id')
            password = request.form.get('password')
            db = get_db_connection()
            cursor = db.cursor(dictionary=True)
            cursor.execute("SELECT * FROM moderators WHERE mod_id = %s", (mod_id,))
            moderator = cursor.fetchone()
            cursor.close()
            db.close()
            
            if moderator and check_password_hash(moderator['password_hash'], password):
                session['moderator_id'] = moderator['id']
                session['moderator_name'] = moderator['name']
                session['user_type'] = 'moderator'
                return redirect(url_for('admin_dashboard'))
            else:
                flash('Invalid moderator ID or password', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        college_id = request.form.get('college_id')
        branch = request.form.get('branch', 'CSE')
        password = request.form.get('password')
        password_hash = generate_password_hash(password)
        
        db = get_db_connection()
        cursor = db.cursor()
        
        try:
            cursor.execute(
                "INSERT INTO users (name, college_id, branch, password_hash) VALUES (%s, %s, %s, %s)",
                (name, college_id, branch, password_hash)
            )
            db.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except mysql.connector.IntegrityError:
            flash('College ID already exists', 'error')
        finally:
            cursor.close()
            db.close()
    
    branches = ['CSE', 'ECE', 'ME', 'CIVIL', 'EEE']
    return render_template('register.html', branches=branches)

@app.route('/chat', methods=['GET', 'POST'])
def chat():
    if 'user_id' not in session or session.get('user_type') != 'student':
        return redirect(url_for('login'))
    
    messages = []
    
    if request.method == 'POST':
        question = request.form.get('question')
        
        if question:
            query_type, answer = get_answer_from_database(
                question, 
                user_branch=session.get('user_branch'),
                user_id=session['user_id']
            )
            
            db = get_db_connection()
            cursor = db.cursor()
            cursor.execute(
                "INSERT INTO chat_logs (user_id, question, answer) VALUES (%s, %s, %s)",
                (session['user_id'], question, answer)
            )
            db.commit()
            cursor.close()
            db.close()
    
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute(
        "SELECT question, answer, created_at FROM chat_logs WHERE user_id = %s ORDER BY created_at ASC",
        (session['user_id'],)
    )
    messages = cursor.fetchall()
    cursor.close()
    db.close()
    
    return render_template('chat.html', messages=messages, user_name=session['user_name'])

@app.route('/clear_chat', methods=['POST'])
def clear_chat():
    if 'user_id' not in session or session.get('user_type') != 'student':
        return redirect(url_for('login'))
    
    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("DELETE FROM chat_logs WHERE user_id = %s", (session['user_id'],))
    db.commit()
    cursor.close()
    db.close()
    
    flash('Chat history cleared successfully!', 'success')
    return redirect(url_for('chat'))

@app.route('/admin_dashboard', methods=['GET', 'POST'])
def admin_dashboard():
    if 'moderator_id' not in session or session.get('user_type') != 'moderator':
        return redirect(url_for('login'))
    
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'add_schedule':
            cursor.execute(
                "INSERT INTO schedule (course, day, time, room, branch) VALUES (%s, %s, %s, %s, %s)",
                (request.form.get('course'), request.form.get('day'),
                 request.form.get('time'), request.form.get('room'), request.form.get('branch'))
            )
            db.commit()
            flash('Schedule added successfully', 'success')
        elif action == 'add_restaurant':
            cursor.execute(
                "INSERT INTO restaurants (name, cuisine, address, rating) VALUES (%s, %s, %s, %s)",
                (request.form.get('name'), request.form.get('cuisine'),
                 request.form.get('address'), request.form.get('rating'))
            )
            db.commit()
            flash('Restaurant added successfully', 'success')
        elif action == 'add_hostel':
            cursor.execute(
                "INSERT INTO hostels (name, address, capacity) VALUES (%s, %s, %s)",
                (request.form.get('name'), request.form.get('address'),
                 request.form.get('capacity'))
            )
            db.commit()
            flash('Hostel added successfully', 'success')
        elif action == 'add_gym':
            cursor.execute(
                "INSERT INTO gyms (name, address, features) VALUES (%s, %s, %s)",
                (request.form.get('name'), request.form.get('address'),
                 request.form.get('features'))
            )
            db.commit()
            flash('Gym added successfully', 'success')
        elif action == 'add_club':
            cursor.execute(
                "INSERT INTO clubs (name, brief_intro, domains) VALUES (%s, %s, %s)",
                (request.form.get('club_name'), request.form.get('club_intro'),
                 request.form.get('club_domains'))
            )
            db.commit()
            flash('Club added successfully', 'success')
        elif action.startswith('delete_'):
            table = action.replace('delete_', '')
            cursor.execute(f"DELETE FROM {table} WHERE id = %s", (request.form.get('id'),))
            db.commit()
            flash(f'{table.title()} deleted successfully', 'success')
    
    cursor.execute("SELECT * FROM schedule ORDER BY branch, day, time")
    schedules = cursor.fetchall()
    cursor.execute("SELECT * FROM restaurants ORDER BY rating DESC")
    restaurants = cursor.fetchall()
    cursor.execute("SELECT * FROM hostels ORDER BY name")
    hostels = cursor.fetchall()
    cursor.execute("SELECT * FROM gyms ORDER BY name")
    gyms = cursor.fetchall()
    cursor.execute("SELECT * FROM clubs ORDER BY name")
    clubs = cursor.fetchall()
    
    cursor.close()
    db.close()
    
    branches = ['CSE', 'ECE', 'ME', 'CIVIL', 'EEE']
    
    return render_template(
        'admin_dashboard.html',
        moderator_name=session['moderator_name'],
        schedules=schedules,
        restaurants=restaurants,
        hostels=hostels,
        gyms=gyms,
        clubs=clubs,
        branches=branches
    )

@app.route('/analytics')
def analytics():
    if 'moderator_id' not in session or session.get('user_type') != 'moderator':
        return redirect(url_for('login'))
    
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    
    cursor.execute("SELECT COUNT(*) as total FROM chat_logs")
    total_chats = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(DISTINCT user_id) as active FROM chat_logs")
    active_users = cursor.fetchone()['active']
    
    cursor.execute("""
        SELECT question, COUNT(*) as freq
        FROM chat_logs
        GROUP BY question
        ORDER BY freq DESC
        LIMIT 5
    """)
    top_questions = cursor.fetchall()
    
    cursor.execute("""
        SELECT u.name, u.college_id, COUNT(c.id) as chat_count
        FROM users u
        JOIN chat_logs c ON u.id = c.user_id
        GROUP BY u.id
        ORDER BY chat_count DESC
        LIMIT 5
    """)
    top_users = cursor.fetchall()
    
    cursor.execute("""
        SELECT DATE(created_at) as date, COUNT(*) as count
        FROM chat_logs
        WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        GROUP BY DATE(created_at)
        ORDER BY date DESC
    """)
    daily_stats = cursor.fetchall()
    
    cursor.close()
    db.close()
    
    return render_template(
        'analytics.html',
        moderator_name=session['moderator_name'],
        total_chats=total_chats,
        active_users=active_users,
        top_questions=top_questions,
        top_users=top_users,
        daily_stats=daily_stats
    )

@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    flash('You have been logged out successfully', 'success')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)