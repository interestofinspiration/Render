#!/usr/bin/env python3
"""
Script de configuration automatique pour El Mundo Arena
Génère les credentials et crée le fichier .env
"""

import secrets
import string
import os
import sys

def generate_secret_key(length=64):
    """Génère une clé secrète aléatoire"""
    return secrets.token_hex(length // 2)

def generate_password(length=16):
    """Génère un mot de passe fort"""
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    password = ''.join(secrets.choice(alphabet) for _ in range(length))
    return password

def generate_username():
    """Génère un nom d'utilisateur admin"""
    return f"admin_{secrets.token_hex(4)}"

def create_env_file():
    """Crée le fichier .env avec des valeurs sécurisées"""
    
    print("=" * 60)
    print("🔐 Configuration de El Mundo Arena")
    print("=" * 60)
    print()
    
    # Vérifier si .env existe déjà
    if os.path.exists('.env'):
        response = input("⚠️  Le fichier .env existe déjà. Voulez-vous le remplacer? (o/N): ")
        if response.lower() != 'o':
            print("❌ Configuration annulée.")
            sys.exit(0)
        print()
    
    # Générer les credentials
    print("🔑 Génération des credentials sécurisés...")
    secret_key = generate_secret_key()
    admin_username = input("Nom d'utilisateur admin (vide = généré automatiquement): ").strip()
    if not admin_username:
        admin_username = generate_username()
    admin_password = generate_password()
    
    print(f"✅ Username admin: {admin_username}")
    print(f"✅ Password admin: {admin_password}")
    print(f"⚠️  SAUVEGARDEZ CES IDENTIFIANTS DANS UN ENDROIT SÛR!")
    print()
    
    # Configuration CORS
    print("🌐 Configuration CORS")
    print("Exemples:")
    print("  - Local: http://localhost:5000")
    print("  - Production: https://votre-domaine.com,https://www.votre-domaine.com")
    allowed_origins = input("Domaines autorisés (séparés par des virgules): ").strip()
    
    if not allowed_origins:
        allowed_origins = "http://localhost:5000,http://127.0.0.1:5000"
        print(f"ℹ️  Utilisation des valeurs par défaut: {allowed_origins}")
    print()
    
    # Configuration serveur
    print("⚙️  Configuration serveur")
    host = input("Host (vide = 0.0.0.0): ").strip() or "0.0.0.0"
    port = input("Port (vide = 5000): ").strip() or "5000"
    
    environment = input("Environnement (development/production, vide = production): ").strip()
    if environment.lower() not in ['development', 'production']:
        environment = 'production'
    print()
    
    # Créer le contenu .env
    env_content = f"""# ===== SÉCURITÉ (OBLIGATOIRE) =====
# Ne JAMAIS committer ce fichier dans Git!

# Clé secrète Flask (générée automatiquement)
SECRET_KEY={secret_key}

# Identifiants admin (SAUVEGARDEZ-LES!)
ADMIN_USERNAME={admin_username}
ADMIN_PASSWORD={admin_password}

# ===== CORS =====
# Domaines autorisés pour les requêtes cross-origin
ALLOWED_ORIGINS={allowed_origins}

# ===== BASE DE DONNÉES =====
DATABASE_URL=elmundo.db

# ===== MONITORING (OPTIONNEL) =====
# Sentry DSN pour le monitoring des erreurs
SENTRY_DSN=

# ===== CONFIGURATION SERVEUR =====
HOST={host}
PORT={port}
FLASK_ENV={environment}

# Mode maintenance (true/false)
MAINTENANCE_MODE=false

# ===== NOTES =====
# Pour changer ces valeurs, modifiez ce fichier et redémarrez le serveur
# Pour réinitialiser, supprimez ce fichier et relancez setup.py
"""
    
    # Écrire le fichier
    with open('.env', 'w', encoding='utf-8') as f:
        f.write(env_content)
    
    print("✅ Fichier .env créé avec succès!")
    print()
    
    # Créer .gitignore si nécessaire
    gitignore_entries = [".env", "*.db", "logs/", "backups/", "__pycache__/", "*.pyc", "local_save.json"]
    
    if os.path.exists('.gitignore'):
        with open('.gitignore', 'r', encoding='utf-8') as f:
            existing = f.read()
    else:
        existing = ""
    
    new_entries = []
    for entry in gitignore_entries:
        if entry not in existing:
            new_entries.append(entry)
    
    if new_entries:
        with open('.gitignore', 'a', encoding='utf-8') as f:
            if existing and not existing.endswith('\n'):
                f.write('\n')
            f.write('\n'.join(new_entries) + '\n')
        print("✅ Fichier .gitignore mis à jour")
    
    print()
    print("=" * 60)
    print("✅ CONFIGURATION TERMINÉE!")
    print("=" * 60)
    print()
    print("📝 IDENTIFIANTS ADMIN:")
    print(f"   Username: {admin_username}")
    print(f"   Password: {admin_password}")
    print()
    print("⚠️  IMPORTANT:")
    print("   - Sauvegardez ces identifiants dans un endroit sûr")
    print("   - Ne partagez jamais le fichier .env")
    print("   - Le fichier .env a été ajouté à .gitignore")
    print()
    print("🚀 PROCHAINES ÉTAPES:")
    print("   1. Vérifiez le fichier .env")
    print("   2. Lancez le serveur: python server.py")
    print("   3. Connectez-vous à l'admin panel avec les identifiants ci-dessus")
    print()
    print("📚 Documentation complète: Voir DEPLOY_GUIDE.md")
    print("=" * 60)

def create_config_ini():
    """Crée le fichier config.ini pour le client"""
    
    if os.path.exists('config.ini'):
        return
    
    print()
    print("🎮 Création du fichier config.ini pour le client...")
    
    server_url = input("URL du serveur (vide = http://localhost:5000): ").strip()
    if not server_url:
        server_url = "http://localhost:5000"
    
    config_content = f"""[Network]
server_url = {server_url}
auto_detect = true
connection_timeout = 10

[Audio]
master_volume = 0.7
sfx_enabled = true

[Game]
show_fps = false
particle_effects = true
"""
    
    with open('config.ini', 'w', encoding='utf-8') as f:
        f.write(config_content)
    
    print("✅ Fichier config.ini créé")

def create_directories():
    """Crée les dossiers nécessaires"""
    directories = ['logs', 'backups', 'sounds']
    
    for directory in directories:
        if not os.path.exists(directory):
            os.makedirs(directory)
            print(f"✅ Dossier créé: {directory}/")

def main():
    try:
        # Créer le fichier .env
        create_env_file()
        
        # Créer config.ini
        create_config_ini()
        
        # Créer les dossiers
        print()
        print("📁 Création des dossiers nécessaires...")
        create_directories()
        
        print()
        print("🎉 Configuration terminée avec succès!")
        
    except KeyboardInterrupt:
        print("\n\n❌ Configuration interrompue par l'utilisateur")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Erreur: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()