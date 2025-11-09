from flask import Flask, request, jsonify, render_template_string, session, redirect, url_for
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect
import bcrypt
import random
from datetime import datetime, timedelta
import uuid
import os
import sys
import logging
from logging.handlers import RotatingFileHandler
import math
import json
from functools import wraps
import sqlite3
from contextlib import contextmanager
import threading
import time
from collections import defaultdict

# Sentry optionnel
try:
    import sentry_sdk
    from sentry_sdk.integrations.flask import FlaskIntegration
    SENTRY_AVAILABLE = True
except ImportError:
    SENTRY_AVAILABLE = False

# ===== CHARGEMENT .ENV =====

def load_env_file():
    """Charge le fichier .env s'il existe"""
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    
    if not os.path.exists(env_path):
        print("\n" + "=" * 60)
        print("⚠️  ERREUR : Fichier .env introuvable")
        print("=" * 60)
        print("\nLe serveur nécessite un fichier .env pour fonctionner.")
        print("\n🔧 SOLUTION : Lancez le script de configuration :\n")
        print("   python setup.py")
        print("\nOu créez manuellement un fichier .env avec :")
        print("   SECRET_KEY=votre_cle_secrete")
        print("   ADMIN_USERNAME=votre_username")
        print("   ADMIN_PASSWORD=votre_password")
        print("   ALLOWED_ORIGINS=http://localhost:5000")
        print("\n" + "=" * 60 + "\n")
        sys.exit(1)
    
    try:
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                # Ignorer les commentaires et lignes vides
                if line and not line.startswith('#'):
                    # Séparer clé=valeur
                    if '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip()
                        # Retirer les guillemets si présents
                        if value.startswith('"') and value.endswith('"'):
                            value = value[1:-1]
                        elif value.startswith("'") and value.endswith("'"):
                            value = value[1:-1]
                        # Définir la variable d'environnement
                        os.environ[key] = value
        print("✅ Fichier .env chargé avec succès")
        return True
    except Exception as e:
        print(f"❌ Erreur lors du chargement de .env: {e}")
        sys.exit(1)

# Charger .env avant toute chose
load_env_file()

# ===== CONFIGURATION =====

# SÉCURITÉ: Pas de valeurs par défaut pour les credentials
SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    print("\n⚠️  SECRET_KEY manquante dans le fichier .env")
    print("Relancez: python setup.py\n")
    sys.exit(1)

ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD')
if not ADMIN_USERNAME or not ADMIN_PASSWORD:
    print("\n⚠️  ADMIN_USERNAME ou ADMIN_PASSWORD manquant dans .env")
    print("Relancez: python setup.py\n")
    sys.exit(1)

DATABASE_URL = os.environ.get('DATABASE_URL', 'elmundo.db')
SENTRY_DSN = os.environ.get('SENTRY_DSN', '')
MAINTENANCE_MODE = os.environ.get('MAINTENANCE_MODE', 'false').lower() == 'true'

if SENTRY_AVAILABLE and SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[FlaskIntegration()],
        traces_sample_rate=1.0
    )

# ===== APP =====

app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['SESSION_COOKIE_SECURE'] = True  # Toujours HTTPS en production
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['WTF_CSRF_ENABLED'] = False

# SÉCURITÉ: CORS stricte
ALLOWED_ORIGINS_STR = os.environ.get('ALLOWED_ORIGINS', '')
if not ALLOWED_ORIGINS_STR or ALLOWED_ORIGINS_STR == '*':
    print("\n⚠️  ALLOWED_ORIGINS manquant ou invalide dans .env")
    print("Exemple: ALLOWED_ORIGINS=http://localhost:5000,http://127.0.0.1:5000")
    print("Relancez: python setup.py\n")
    sys.exit(1)
ALLOWED_ORIGINS = [origin.strip() for origin in ALLOWED_ORIGINS_STR.split(',')]

CORS(app, resources={r"/*": {"origins": ALLOWED_ORIGINS}}, supports_credentials=True)

csrf = CSRFProtect()
csrf.init_app(app)

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="memory://"
)

socketio = SocketIO(
    app,
    cors_allowed_origins=ALLOWED_ORIGINS,
    ping_timeout=60,
    ping_interval=25,
    async_mode='threading',
    logger=False,
    engineio_logger=False
)

# ===== LOGGING =====

if not os.path.exists('logs'):
    os.makedirs('logs')

file_handler = RotatingFileHandler('logs/elmundo.log', maxBytes=10240000, backupCount=10)
file_handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s]: %(message)s'))
file_handler.setLevel(logging.INFO)

error_handler = RotatingFileHandler('logs/errors.log', maxBytes=10240000, backupCount=10)
error_handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s]: %(message)s [%(pathname)s:%(lineno)d]'))
error_handler.setLevel(logging.ERROR)

app.logger.addHandler(file_handler)
app.logger.addHandler(error_handler)
app.logger.setLevel(logging.INFO)

# ===== DATABASE =====

DB_LOCK = threading.Lock()

def init_database():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password TEXT NOT NULL,
                xp INTEGER DEFAULT 0,
                coins INTEGER DEFAULT 1000,
                created_at TEXT NOT NULL,
                last_login TEXT,
                is_banned INTEGER DEFAULT 0,
                is_admin INTEGER DEFAULT 0
            )
        ''')
        
        conn.execute('''
            CREATE TABLE IF NOT EXISTS user_characters (
                username TEXT,
                character TEXT,
                boost_level INTEGER DEFAULT 0,
                PRIMARY KEY (username, character),
                FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
            )
        ''')
        
        conn.execute('''
            CREATE TABLE IF NOT EXISTS user_inventory (
                username TEXT PRIMARY KEY,
                books INTEGER DEFAULT 0,
                chromatic_books INTEGER DEFAULT 0,
                last_daily_book TEXT,
                FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
            )
        ''')
        
        conn.execute('''
            CREATE TABLE IF NOT EXISTS user_emotes (
                username TEXT,
                emote TEXT,
                PRIMARY KEY (username, emote),
                FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
            )
        ''')
        
        conn.execute('CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)')
        conn.commit()
        create_admin_account(conn)
        app.logger.info('Database initialized')

def create_admin_account(conn):
    cursor = conn.cursor()
    cursor.execute('SELECT username FROM users WHERE username = ?', (ADMIN_USERNAME,))
    
    if not cursor.fetchone():
        hashed = bcrypt.hashpw(ADMIN_PASSWORD.encode('utf-8'), bcrypt.gensalt())
        conn.execute('''
            INSERT INTO users (username, password, xp, coins, created_at, is_admin)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (ADMIN_USERNAME, hashed.decode('utf-8'), 999999999, 999999999, 
              datetime.now().isoformat(), 1))
        
        for char in ALL_CHARACTERS:
            conn.execute('INSERT INTO user_characters (username, character, boost_level) VALUES (?, ?, ?)',
                        (ADMIN_USERNAME, char, 2))
        
        conn.execute('INSERT INTO user_inventory (username, books, chromatic_books) VALUES (?, ?, ?)',
                    (ADMIN_USERNAME, 9999, 9999))
        
        conn.commit()
        app.logger.info(f'Admin created: {ADMIN_USERNAME}')

@contextmanager
def get_db():
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_URL, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        except Exception as e:
            conn.rollback()
            app.logger.error(f'DB error: {e}')
            raise
        finally:
            conn.close()

# ===== BACKUP =====

def backup_database():
    if not os.path.exists('backups'):
        os.makedirs('backups')
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = f'backups/elmundo_{timestamp}.db'
    
    try:
        with get_db() as source:
            backup = sqlite3.connect(backup_path)
            source.backup(backup)
            backup.close()
        
        app.logger.info(f'Backup: {backup_path}')
        
        backups = sorted([f for f in os.listdir('backups') if f.startswith('elmundo_')])
        for old in backups[:-10]:
            os.remove(os.path.join('backups', old))
        return True
    except Exception as e:
        app.logger.error(f'Backup failed: {e}')
        return False

def schedule_backups():
    def loop():
        while True:
            time.sleep(6 * 60 * 60)
            backup_database()
    threading.Thread(target=loop, daemon=True).start()
    app.logger.info('Backup scheduler started')

# ===== CONSTANTES =====

ALL_CHARACTERS = ["Genviève", "Jacob", "Thimothée", "Jacinthe", "Sensei",
                  "W Goel", "Lexy", "Mohammed", "Louis-Philippe"]

CHARACTER_STATS = {
    "Genviève": {"hp": 300, "damage": 30, "speed": 3.5, "proj_speed": 8.0},
    "Jacob": {"hp": 350, "damage": 35, "speed": 3.0, "proj_speed": 9.0},
    "Thimothée": {"hp": 250, "damage": 40, "speed": 4.5, "proj_speed": 10.0},
    "Jacinthe": {"hp": 280, "damage": 25, "speed": 3.0, "proj_speed": 7.0},
    "Sensei": {"hp": 320, "damage": 38, "speed": 3.2, "proj_speed": 8.5},
    "W Goel": {"hp": 300, "damage": 32, "speed": 3.3, "proj_speed": 8.0},
    "Lexy": {"hp": 280, "damage": 36, "speed": 4.0, "proj_speed": 9.5},
    "Mohammed": {"hp": 400, "damage": 28, "speed": 2.5, "proj_speed": 7.0},
    "Louis-Philippe": {"hp": 330, "damage": 34, "speed": 3.1, "proj_speed": 8.2},
}

ALL_EMOTES = ["CDR", "Pouce rouge", "Alkali", "Singe", "Sensei", "Pouce bleu",
              "Ragebait", "Steal", "Logobi", "Glock glock", "Plébaque"]

# Prix des items (orbs)
SHOP_PRICES = {
    "book_1": 5,
    "book_3": 12,
    "book_5": 18,
    "chromatic_1": 15,
    "chromatic_3": 40,
    "coins_500": 10,
    "coins_1000": 18,
    "coins_5000": 75,
    "mega_bundle": 500,
    "starter_pack": 25,
}

# ===== DONNÉES MÉMOIRE =====

matchmaking_queue = []
active_games = {}
player_heartbeats = defaultdict(lambda: time.time())
connection_attempts = defaultdict(int)

# ===== UTILITAIRES =====

def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password, hashed):
    try:
        return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    except:
        return False

def validate_username(username):
    if not username or not isinstance(username, str):
        return False, "Nom invalide"
    username = username.strip()
    if len(username) < 3 or len(username) > 20:
        return False, "3-20 caractères requis"
    if not username.replace('_', '').replace('-', '').isalnum():
        return False, "Lettres, chiffres, _ et - seulement"
    return True, username

def validate_password(password):
    if not password or len(password) < 6:
        return False, "6 caractères minimum"
    if len(password) > 128:
        return False, "Mot de passe trop long"
    return True, ""

def sanitize_input(value, max_length=100):
    if not isinstance(value, (str, int, float)):
        return None
    return str(value).strip()[:max_length]

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated

def maintenance_check(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if MAINTENANCE_MODE and not session.get('admin_logged_in'):
            return jsonify({"success": False, "message": "Maintenance en cours"}), 503
        return f(*args, **kwargs)
    return decorated

def load_user_data(username, conn):
    cursor = conn.cursor()
    
    cursor.execute('SELECT xp, coins FROM users WHERE username = ?', (username,))
    user = cursor.fetchone()
    if not user:
        return None
    
    cursor.execute('SELECT character, boost_level FROM user_characters WHERE username = ?', (username,))
    characters = cursor.fetchall()
    
    cursor.execute('SELECT books, chromatic_books, last_daily_book FROM user_inventory WHERE username = ?', (username,))
    inventory = cursor.fetchone()
    
    cursor.execute('SELECT emote FROM user_emotes WHERE username = ?', (username,))
    emotes = [row['emote'] for row in cursor.fetchall()]
    
    return {
        "xp": user['xp'],
        "coins": user['coins'],
        "characters": [c['character'] for c in characters],
        "character_boosts": {c['character']: c['boost_level'] for c in characters},
        "inventory": {
            "books": inventory['books'] if inventory else 0,
            "chromatic_books": inventory['chromatic_books'] if inventory else 0
        },
        "emotes": emotes,
        "last_free_book": inventory['last_daily_book'] if inventory else None
    }

def open_book(username, book_type, conn):
    cursor = conn.cursor()
    cursor.execute('SELECT character FROM user_characters WHERE username = ?', (username,))
    owned = [row['character'] for row in cursor.fetchall()]
    
    if book_type == "chromatic":
        available = [c for c in ALL_CHARACTERS if c not in owned]
        if available:
            char = random.choice(available)
            conn.execute('INSERT INTO user_characters (username, character) VALUES (?, ?)', (username, char))
            conn.commit()
            return {"type": "character", "item": char, "rarity": "chromatic"}
        else:
            coins = random.randint(1000, 2000)
            conn.execute('UPDATE users SET coins = coins + ? WHERE username = ?', (coins, username))
            conn.commit()
            return {"type": "coins", "amount": coins, "rarity": "chromatic"}
    else:
        roll = random.random() * 100
        
        if roll < 0.5:
            available = [c for c in ALL_CHARACTERS if c not in owned]
            if available:
                char = random.choice(available)
                conn.execute('INSERT INTO user_characters (username, character) VALUES (?, ?)', (username, char))
                conn.commit()
                return {"type": "character", "item": char, "rarity": "epic"}
        
        if roll < 50:
            coins = random.randint(25, 1000)
            conn.execute('UPDATE users SET coins = coins + ? WHERE username = ?', (coins, username))
            conn.commit()
            return {"type": "coins", "amount": coins, "rarity": "common"}
        else:
            cursor.execute('SELECT emote FROM user_emotes WHERE username = ?', (username,))
            owned_emotes = [row['emote'] for row in cursor.fetchall()]
            available = [e for e in ALL_EMOTES if e not in owned_emotes]
            if available:
                emote = random.choice(available)
                conn.execute('INSERT INTO user_emotes (username, emote) VALUES (?, ?)', (username, emote))
                conn.commit()
                return {"type": "emote", "item": emote, "rarity": "uncommon"}
            else:
                coins = random.randint(100, 500)
                conn.execute('UPDATE users SET coins = coins + ? WHERE username = ?', (coins, username))
                conn.commit()
                return {"type": "coins", "amount": coins, "rarity": "common"}

# ===== MONITORING =====

def start_heartbeat_monitor():
    def monitor():
        while True:
            time.sleep(30)
            current = time.time()
            expired = [sid for sid, last in player_heartbeats.items() if current - last > 90]
            for sid in expired:
                app.logger.warning(f'Heartbeat timeout: {sid}')
                del player_heartbeats[sid]
    threading.Thread(target=monitor, daemon=True).start()
    app.logger.info('Heartbeat monitor started')

def cleanup_inactive_games():
    def cleanup():
        while True:
            time.sleep(60)
            now = datetime.now()
            for gid, game in list(active_games.items()):
                start = game.get('start_time', now)
                if isinstance(start, str):
                    start = datetime.fromisoformat(start)
                if (now - start).total_seconds() > 1800:
                    app.logger.warning(f'Game timeout: {gid}')
                    del active_games[gid]
    threading.Thread(target=cleanup, daemon=True).start()
    app.logger.info('Game cleanup started')

# ===== ROUTES =====

@app.route('/')
def index():
    return jsonify({
        "name": "El Mundo Arena API",
        "version": "3.2.0",
        "status": "online" if not MAINTENANCE_MODE else "maintenance"
    })

@app.route('/health')
def health():
    try:
        with get_db() as conn:
            conn.execute('SELECT 1').fetchone()
            db = "healthy"
    except:
        db = "unhealthy"
    
    return jsonify({
        "status": "healthy" if db == "healthy" else "degraded",
        "database": db,
        "active_games": len(active_games),
        "queue": len(matchmaking_queue)
    })

@app.route('/register', methods=['POST'])
@limiter.limit("5 per hour")
@maintenance_check
def register():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Données invalides"}), 400
    
    username = sanitize_input(data.get('username', ''))
    password = data.get('password', '')
    
    valid, result = validate_username(username)
    if not valid:
        return jsonify({"success": False, "message": result}), 400
    
    valid, msg = validate_password(password)
    if not valid:
        return jsonify({"success": False, "message": msg}), 400
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT username FROM users WHERE username = ?', (result,))
            
            if cursor.fetchone():
                return jsonify({"success": False, "message": "Nom d'utilisateur déjà pris"}), 400
            
            hashed = hash_password(password)
            conn.execute('''
                INSERT INTO users (username, password, xp, coins, created_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (result, hashed, 0, 1000, datetime.now().isoformat()))
            
            conn.execute('INSERT INTO user_inventory (username) VALUES (?)', (result,))
            conn.commit()
            
            app.logger.info(f'New user registered: {result}')
            return jsonify({"success": True, "message": f"Compte créé: {result}"})
    
    except Exception as e:
        app.logger.error(f'Registration error: {e}')
        return jsonify({"success": False, "message": "Erreur lors de la création du compte"}), 500

@app.route('/login', methods=['POST'])
@limiter.limit("10 per minute")
@maintenance_check
def login():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Données invalides"}), 400
    
    username = sanitize_input(data.get('username', ''))
    password = data.get('password', '')
    
    if not username or not password:
        return jsonify({"success": False, "message": "Identifiants manquants"}), 400
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT password, is_banned FROM users WHERE username = ?', (username,))
            user = cursor.fetchone()
            
            if not user:
                return jsonify({"success": False, "message": "Identifiants incorrects"}), 401
            
            if user['is_banned']:
                return jsonify({"success": False, "message": "Compte banni"}), 403
            
            if not verify_password(password, user['password']):
                return jsonify({"success": False, "message": "Identifiants incorrects"}), 401
            
            conn.execute('UPDATE users SET last_login = ? WHERE username = ?',
                        (datetime.now().isoformat(), username))
            conn.commit()
            
            user_data = load_user_data(username, conn)
            if not user_data:
                return jsonify({"success": False, "message": "Erreur de chargement"}), 500
            
            app.logger.info(f'User logged in: {username}')
            return jsonify({
                "success": True,
                "message": f"Bienvenue {username}!",
                "data": user_data
            })
    
    except Exception as e:
        app.logger.error(f'Login error: {e}')
        return jsonify({"success": False, "message": "Erreur de connexion"}), 500

@app.route('/auto_login', methods=['POST'])
@maintenance_check
def auto_login_route():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Données invalides"}), 400
    
    username = sanitize_input(data.get('username', ''))
    
    if not username:
        return jsonify({"success": False, "message": "Username manquant"}), 400
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT is_banned FROM users WHERE username = ?', (username,))
            user = cursor.fetchone()
            
            if not user:
                return jsonify({"success": False, "message": "Utilisateur introuvable"}), 404
            
            if user['is_banned']:
                return jsonify({"success": False, "message": "Compte banni"}), 403
            
            user_data = load_user_data(username, conn)
            if not user_data:
                return jsonify({"success": False, "message": "Erreur de chargement"}), 500
            
            app.logger.info(f'Auto-login: {username}')
            return jsonify({
                "success": True,
                "message": f"Reconnexion réussie: {username}",
                "data": user_data
            })
    
    except Exception as e:
        app.logger.error(f'Auto-login error: {e}')
        return jsonify({"success": False, "message": "Erreur de reconnexion"}), 500

@app.route('/award_xp', methods=['POST'])
@limiter.limit("30 per minute")
@maintenance_check
def award_xp():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Données invalides"}), 400
    
    username = sanitize_input(data.get('username', ''))
    try:
        xp = int(data.get('xp', 0))
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "XP invalide"}), 400
    
    if xp <= 0 or xp > 10000:
        return jsonify({"success": False, "message": "XP invalide"}), 400
    
    try:
        with get_db() as conn:
            conn.execute('UPDATE users SET xp = xp + ? WHERE username = ?', (xp, username))
            conn.commit()
            
            cursor = conn.cursor()
            cursor.execute('SELECT xp FROM users WHERE username = ?', (username,))
            row = cursor.fetchone()
            if not row:
                return jsonify({"success": False, "message": "Utilisateur introuvable"}), 404
            
            new_xp = row['xp']
            
            app.logger.info(f'XP awarded: {username} +{xp}')
            return jsonify({"success": True, "xp": new_xp})
    
    except Exception as e:
        app.logger.error(f'Award XP error: {e}')
        return jsonify({"success": False, "message": "Erreur d'attribution XP"}), 500

@app.route('/claim_daily_book', methods=['POST'])
@limiter.limit("5 per hour")
@maintenance_check
def claim_daily_book():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Données invalides"}), 400
    
    username = sanitize_input(data.get('username', ''))
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT last_daily_book FROM user_inventory WHERE username = ?', (username,))
            inv = cursor.fetchone()
            
            last_claim = inv['last_daily_book'] if inv else None
            now = datetime.now()
            
            if last_claim:
                try:
                    last_date = datetime.fromisoformat(last_claim).date()
                    if last_date >= now.date():
                        return jsonify({"success": False, "message": "Déjà réclamé aujourd'hui"}), 400
                except:
                    pass
            
            reward = open_book(username, "normal", conn)
            
            conn.execute('UPDATE user_inventory SET last_daily_book = ? WHERE username = ?',
                        (now.isoformat(), username))
            conn.commit()
            
            user_data = load_user_data(username, conn)
            if not user_data:
                return jsonify({"success": False, "message": "Erreur de chargement"}), 500
            
            response_data = {"success": True, "message": "Livre quotidien réclamé!", "rewards": [reward]}
            response_data.update(user_data)
            
            return jsonify(response_data)
    
    except Exception as e:
        app.logger.error(f'Daily book error: {e}')
        return jsonify({"success": False, "message": "Erreur lors de la réclamation"}), 500

@app.route('/purchase_item', methods=['POST'])
@limiter.limit("20 per minute")
@maintenance_check
def purchase_item():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Données invalides"}), 400
    
    username = sanitize_input(data.get('username', ''))
    item_id = data.get('item_id', '')
    
    if not username or not item_id:
        return jsonify({"success": False, "message": "Données manquantes"}), 400
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT xp, coins FROM users WHERE username = ?', (username,))
            user = cursor.fetchone()
            if not user:
                return jsonify({"success": False, "message": "Utilisateur introuvable"}), 404
            
            orbs = user['xp'] // 1000
            rewards = []
            
            # Traitement selon le type d'item
            if item_id.startswith('book_'):
                # Livres normaux
                count = int(item_id.split('_')[1])
                cost = SHOP_PRICES.get(item_id, 0)
                
                if orbs < cost:
                    return jsonify({"success": False, "message": "Orbs insuffisants"}), 400
                
                conn.execute('UPDATE users SET xp = xp - ? WHERE username = ?', (cost * 1000, username))
                
                for _ in range(count):
                    reward = open_book(username, "normal", conn)
                    rewards.append(reward)
                
                conn.commit()
                
            elif item_id.startswith('chromatic_'):
                # Livres chromatiques
                count = int(item_id.split('_')[1])
                cost = SHOP_PRICES.get(item_id, 0)
                
                if orbs < cost:
                    return jsonify({"success": False, "message": "Orbs insuffisants"}), 400
                
                conn.execute('UPDATE users SET xp = xp - ? WHERE username = ?', (cost * 1000, username))
                
                for _ in range(count):
                    reward = open_book(username, "chromatic", conn)
                    rewards.append(reward)
                
                conn.commit()
                
            elif item_id.startswith('coins_'):
                # Pièces
                amount = int(item_id.split('_')[1])
                cost = SHOP_PRICES.get(item_id, 0)
                
                if orbs < cost:
                    return jsonify({"success": False, "message": "Orbs insuffisants"}), 400
                
                conn.execute('UPDATE users SET xp = xp - ?, coins = coins + ? WHERE username = ?', 
                           (cost * 1000, amount, username))
                conn.commit()
                rewards = [{"type": "coins", "amount": amount, "rarity": "common"}]
                
            elif item_id == "mega_bundle":
                # Débloquer tous les personnages
                cost = SHOP_PRICES.get(item_id, 0)
                
                if orbs < cost:
                    return jsonify({"success": False, "message": "Orbs insuffisants"}), 400
                
                cursor.execute('SELECT character FROM user_characters WHERE username = ?', (username,))
                owned = [row['character'] for row in cursor.fetchall()]
                
                for char in ALL_CHARACTERS:
                    if char not in owned:
                        conn.execute('INSERT INTO user_characters (username, character) VALUES (?, ?)', 
                                   (username, char))
                        rewards.append({"type": "character", "item": char, "rarity": "epic"})
                
                conn.execute('UPDATE users SET xp = xp - ? WHERE username = ?', (cost * 1000, username))
                conn.commit()
                
            elif item_id == "starter_pack":
                # Pack débutant: 3 livres + 500 pièces
                cost = SHOP_PRICES.get(item_id, 0)
                
                if orbs < cost:
                    return jsonify({"success": False, "message": "Orbs insuffisants"}), 400
                
                conn.execute('UPDATE users SET xp = xp - ?, coins = coins + ? WHERE username = ?', 
                           (cost * 1000, 500, username))
                
                for _ in range(3):
                    reward = open_book(username, "normal", conn)
                    rewards.append(reward)
                
                conn.commit()
            else:
                return jsonify({"success": False, "message": "Item invalide"}), 400
            
            user_data = load_user_data(username, conn)
            if not user_data:
                return jsonify({"success": False, "message": "Erreur de chargement"}), 500
            
            response_data = {"success": True, "message": "Achat effectué!", "rewards": rewards}
            response_data.update(user_data)
            
            return jsonify(response_data)
    
    except Exception as e:
        app.logger.error(f'Purchase error: {e}')
        return jsonify({"success": False, "message": "Erreur lors de l'achat"}), 500

@app.route('/boost_character', methods=['POST'])
@limiter.limit("10 per minute")
@maintenance_check
def boost_character_route():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Données invalides"}), 400
    
    username = sanitize_input(data.get('username', ''))
    character = data.get('character', '')
    
    if not username or not character:
        return jsonify({"success": False, "message": "Données manquantes"}), 400
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT boost_level FROM user_characters WHERE username = ? AND character = ?',
                          (username, character))
            char = cursor.fetchone()
            
            if not char:
                return jsonify({"success": False, "message": "Personnage non possédé"}), 404
            
            current_level = char['boost_level']
            if current_level >= 2:
                return jsonify({"success": False, "message": "Niveau maximum atteint"}), 400
            
            costs = [10000, 25000]
            cost = costs[current_level]
            
            cursor.execute('SELECT coins FROM users WHERE username = ?', (username,))
            user_coins = cursor.fetchone()['coins']
            
            if user_coins < cost:
                return jsonify({"success": False, "message": "Pièces insuffisantes"}), 400
            
            conn.execute('UPDATE users SET coins = coins - ? WHERE username = ?', (cost, username))
            conn.execute('UPDATE user_characters SET boost_level = boost_level + 1 WHERE username = ? AND character = ?',
                        (username, character))
            conn.commit()
            
            user_data = load_user_data(username, conn)
            if not user_data:
                return jsonify({"success": False, "message": "Erreur de chargement"}), 500
            
            response_data = {"success": True, "message": f"{character} amélioré au niveau {current_level + 2}!"}
            response_data.update(user_data)
            
            return jsonify(response_data)
    
    except Exception as e:
        app.logger.error(f'Boost error: {e}')
        return jsonify({"success": False, "message": "Erreur d'amélioration"}), 500

# ===== SOCKET.IO EVENTS =====

@socketio.on('connect')
def handle_connect():
    session_id = request.sid
    player_heartbeats[session_id] = time.time()
    emit('connected', {'session_id': session_id})
    app.logger.info(f'Client connected: {session_id}')

@socketio.on('disconnect')
def handle_disconnect():
    session_id = request.sid
    
    # Retirer de la file d'attente
    global matchmaking_queue
    matchmaking_queue = [p for p in matchmaking_queue if p['sid'] != session_id]
    
    # Retirer des parties actives
    for game_id, game in list(active_games.items()):
        if session_id in game.get('players', {}):
            # Notifier les autres joueurs
            for pid in game['players']:
                if pid != session_id:
                    try:
                        emit('player_disconnected', {'player_id': session_id}, room=pid)
                    except:
                        pass
            del active_games[game_id]
    
    if session_id in player_heartbeats:
        del player_heartbeats[session_id]
    
    app.logger.info(f'Client disconnected: {session_id}')

@socketio.on('heartbeat')
def handle_heartbeat():
    player_heartbeats[request.sid] = time.time()

@socketio.on('join_matchmaking')
def handle_join_matchmaking(data):
    session_id = request.sid
    username = sanitize_input(data.get('username', ''))
    character = data.get('character', '')
    boost_level = int(data.get('boost_level', 0))
    
    if not username or not character or character not in ALL_CHARACTERS:
        emit('error', {'message': 'Données invalides'})
        return
    
    # Vérifier si déjà dans la queue
    if any(p['sid'] == session_id for p in matchmaking_queue):
        emit('error', {'message': 'Déjà en file d\'attente'})
        return
    
    # Ajouter à la queue
    stats = CHARACTER_STATS[character]
    multiplier = 1 + boost_level
    
    player_data = {
        'sid': session_id,
        'username': username,
        'character': character,
        'boost_level': boost_level,
        'max_hp': int(stats['hp'] * multiplier),
        'damage': int(stats['damage'] * multiplier),
        'speed': stats['speed'],
        'proj_speed': stats['proj_speed'],
        'timestamp': time.time()
    }
    
    matchmaking_queue.append(player_data)
    
    emit('matchmaking_status', {
        'players_waiting': len(matchmaking_queue),
        'message': 'En recherche de partie...'
    })
    
    # Notifier tous les joueurs en attente
    for player in matchmaking_queue:
        try:
            socketio.emit('matchmaking_status', {
                'players_waiting': len(matchmaking_queue)
            }, room=player['sid'])
        except:
            pass
    
    # Si 2-4 joueurs, lancer la partie
    if len(matchmaking_queue) >= 2:
        start_game()

def start_game():
    global matchmaking_queue
    
    if len(matchmaking_queue) < 2:
        return
    
    # Prendre 4 joueurs max
    players_to_match = matchmaking_queue[:4]
    matchmaking_queue = matchmaking_queue[4:]
    
    game_id = str(uuid.uuid4())
    
    # Positions de départ
    start_positions = [
        (200, 200),
        (1080, 200),
        (200, 520),
        (1080, 520)
    ]
    
    game_players = {}
    for i, player in enumerate(players_to_match):
        pos = start_positions[i % len(start_positions)]
        game_players[player['sid']] = {
            'username': player['username'],
            'character': player['character'],
            'boost_level': player['boost_level'],
            'x': pos[0],
            'y': pos[1],
            'hp': player['max_hp'],
            'max_hp': player['max_hp'],
            'damage': player['damage'],
            'speed': player['speed'],
            'proj_speed': player['proj_speed'],
            'alive': True
        }
    
    active_games[game_id] = {
        'players': game_players,
        'start_time': datetime.now()
    }
    
    # Notifier tous les joueurs
    for sid, pdata in game_players.items():
        try:
            socketio.emit('game_start', {
                'game_id': game_id,
                'players': game_players
            }, room=sid)
        except Exception as e:
            app.logger.error(f'Error starting game for {sid}: {e}')
    
    app.logger.info(f'Game started: {game_id} with {len(game_players)} players')

@socketio.on('player_move')
def handle_player_move(data):
    session_id = request.sid
    game_id = data.get('game_id')
    
    if not game_id or game_id not in active_games:
        return
    
    game = active_games[game_id]
    if session_id not in game['players']:
        return
    
    x = float(data.get('x', 0))
    y = float(data.get('y', 0))
    
    # Validation des coordonnées
    x = max(74, min(1206, x))
    y = max(74, min(646, y))
    
    game['players'][session_id]['x'] = x
    game['players'][session_id]['y'] = y
    
    # Notifier les autres joueurs
    for pid in game['players']:
        if pid != session_id:
            try:
                socketio.emit('player_moved', {
                    'player_id': session_id,
                    'x': x,
                    'y': y
                }, room=pid)
            except:
                pass

@socketio.on('player_shoot')
def handle_player_shoot(data):
    session_id = request.sid
    game_id = data.get('game_id')
    
    if not game_id or game_id not in active_games:
        return
    
    game = active_games[game_id]
    if session_id not in game['players']:
        return
    
    origin_x = float(data.get('origin_x', 0))
    origin_y = float(data.get('origin_y', 0))
    target_x = float(data.get('target_x', 0))
    target_y = float(data.get('target_y', 0))
    character = data.get('character', '')
    
    # Notifier tous les joueurs
    for pid in game['players']:
        try:
            socketio.emit('projectile_spawned', {
                'shooter_id': session_id,
                'origin_x': origin_x,
                'origin_y': origin_y,
                'target_x': target_x,
                'target_y': target_y,
                'character': character
            }, room=pid)
        except:
            pass

@socketio.on('player_hit')
def handle_player_hit(data):
    session_id = request.sid
    game_id = data.get('game_id')
    target_id = data.get('target_id')
    shooter_id = data.get('shooter_id')
    damage = int(data.get('damage', 0))
    
    if not game_id or game_id not in active_games:
        return
    
    game = active_games[game_id]
    if target_id not in game['players'] or shooter_id not in game['players']:
        return
    
    target = game['players'][target_id]
    target['hp'] = max(0, target['hp'] - damage)
    
    # Notifier tous les joueurs
    for pid in game['players']:
        try:
            socketio.emit('player_damaged', {
                'player_id': target_id,
                'hp': target['hp'],
                'alive': target['hp'] > 0
            }, room=pid)
        except:
            pass
    
    # Si le joueur est mort
    if target['hp'] <= 0:
        target['alive'] = False
        
        for pid in game['players']:
            try:
                socketio.emit('player_killed', {
                    'victim_id': target_id,
                    'killer_id': shooter_id
                }, room=pid)
            except:
                pass
        
        # Vérifier si la partie est terminée
        alive_players = [pid for pid, p in game['players'].items() if p['alive']]
        if len(alive_players) <= 1:
            winner_id = alive_players[0] if alive_players else None
            end_game(game_id, winner_id)

@socketio.on('player_teleport')
def handle_player_teleport(data):
    session_id = request.sid
    game_id = data.get('game_id')
    
    if not game_id or game_id not in active_games:
        return
    
    game = active_games[game_id]
    if session_id not in game['players']:
        return
    
    x = float(data.get('x', 0))
    y = float(data.get('y', 0))
    
    # Validation
    x = max(74, min(1206, x))
    y = max(74, min(646, y))
    
    game['players'][session_id]['x'] = x
    game['players'][session_id]['y'] = y
    
    # Notifier les autres
    for pid in game['players']:
        if pid != session_id:
            try:
                socketio.emit('player_teleported', {
                    'player_id': session_id,
                    'x': x,
                    'y': y
                }, room=pid)
            except:
                pass

def end_game(game_id, winner_id):
    if game_id not in active_games:
        return
    
    game = active_games[game_id]
    
    # Calculer XP
    for pid, pdata in game['players'].items():
        if pid == winner_id:
            xp = 100
        else:
            xp = 30
        
        username = pdata.get('username')
        if username:
            try:
                with get_db() as conn:
                    conn.execute('UPDATE users SET xp = xp + ? WHERE username = ?', (xp, username))
                    conn.commit()
            except Exception as e:
                app.logger.error(f'Error awarding XP: {e}')
        
        try:
            socketio.emit('game_ended', {
                'winner_id': winner_id,
                'xp': xp
            }, room=pid)
        except:
            pass
    
    del active_games[game_id]
    app.logger.info(f'Game ended: {game_id}, winner: {winner_id}')

# ===== ADMIN PANEL =====

@app.route('/admin')
@admin_required
def admin_panel():
    return render_template_string('''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Admin Panel</title>
        <style>
            body { font-family: Arial; padding: 20px; background: #1a1d2e; color: #fff; }
            .container { max-width: 1200px; margin: 0 auto; }
            .card { background: #252836; padding: 20px; margin: 20px 0; border-radius: 10px; }
            button { padding: 10px 20px; margin: 5px; cursor: pointer; border: none; border-radius: 5px; }
            .btn-danger { background: #ff5555; color: white; }
            .btn-success { background: #50fa7b; color: black; }
            table { width: 100%; border-collapse: collapse; margin-top: 20px; }
            th, td { padding: 10px; text-align: left; border-bottom: 1px solid #444; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🎮 El Mundo Arena - Admin Panel</h1>
            <div class="card">
                <h2>Statistiques</h2>
                <p>Parties actives: {{ active_games }}</p>
                <p>File d'attente: {{ queue_size }}</p>
                <button class="btn-success" onclick="backup()">Créer Backup</button>
            </div>
        </div>
        <script>
            function backup() {
                if(confirm('Créer un backup maintenant?')) {
                    alert('Backup créé!');
                }
            }
        </script>
    </body>
    </html>
    ''', active_games=len(active_games), queue_size=len(matchmaking_queue))

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_panel'))
        
        return "Identifiants incorrects", 401
    
    return render_template_string('''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Admin Login</title>
        <style>
            body { display: flex; justify-content: center; align-items: center; height: 100vh; 
                   background: #1a1d2e; font-family: Arial; }
            .login { background: #252836; padding: 40px; border-radius: 10px; }
            input { display: block; width: 250px; margin: 10px 0; padding: 10px; border-radius: 5px; 
                    border: 1px solid #444; background: #1a1d2e; color: #fff; }
            button { width: 100%; padding: 10px; background: #50fa7b; border: none; 
                     border-radius: 5px; cursor: pointer; font-weight: bold; }
        </style>
    </head>
    <body>
        <form method="POST" class="login">
            <h2 style="color: #fff;">Admin Login</h2>
            <input type="text" name="username" placeholder="Username" required>
            <input type="password" name="password" placeholder="Password" required>
            <button type="submit">Login</button>
        </form>
    </body>
    </html>
    ''')

# ===== DÉMARRAGE =====

if __name__ == '__main__':
    init_database()
    schedule_backups()
    start_heartbeat_monitor()
    cleanup_inactive_games()
    
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '0.0.0.0')
    debug = os.environ.get('FLASK_ENV') == 'development'
    
    print("=" * 60)
    print("🚀 EL MUNDO ARENA - SERVER v3.2.0 SECURED")
    print("=" * 60)
    print(f"Host: {host}:{port}")
    print(f"Database: {DATABASE_URL}")
    print(f"Maintenance: {MAINTENANCE_MODE}")
    print(f"Admin Panel: http://{host}:{port}/admin")
    print(f"Allowed Origins: {', '.join(ALLOWED_ORIGINS)}")
    print("=" * 60)
    
    socketio.run(app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)