# 🎮 El Mundo Arena

Jeu multijoueur en ligne avec système de personnages, boosts et boutique.

## 🚀 Démarrage Rapide

### Option 1 : Démarrage Automatique (Recommandé)

**Windows:**
```bash
# Double-cliquez sur start.bat
# OU
start.bat
```

**Linux/Mac:**
```bash
chmod +x start.sh
./start.sh
```

Le script va automatiquement :
- ✅ Vérifier Python
- ✅ Installer les dépendances
- ✅ Générer les credentials sécurisés
- ✅ Créer le fichier `.env`
- ✅ Démarrer le serveur

### Option 2 : Installation Manuelle

```bash
# 1. Installer les dépendances
pip install -r requirements.txt

# 2. Configurer le serveur
python setup.py

# 3. Démarrer le serveur
python server.py

# 4. Démarrer le client (dans un autre terminal)
python client.py
```

## 📋 Prérequis

- Python 3.8 ou supérieur
- pip (gestionnaire de paquets Python)

## 🔐 Premier Lancement

Lors du premier lancement, `setup.py` vous demandera :

1. **Nom d'utilisateur admin** (ou génération automatique)
2. **Domaines autorisés (CORS)** 
   - Local : `http://localhost:5000`
   - Production : `https://votre-domaine.com`
3. **Configuration serveur** (host, port, environnement)

**⚠️ IMPORTANT :** Sauvegardez les identifiants admin affichés !

## 🎯 Fonctionnalités

### ✨ Système de Jeu
- 🏆 Mode Entraînement (solo contre bots)
- ⚔️ Mode Multijoueur (2-4 joueurs en ligne)
- 💫 9 personnages uniques avec stats différentes
- 🔧 Système de boost (x2, x3, x4 multiplicateurs)
- 🎯 Téléportation (personnage Jacinthe)

### 🛒 Économie
- 💰 Système de pièces (coins)
- ✨ Orbs (1 orb = 1000 XP)
- 📖 Livres normaux et chromatiques
- 🎁 Livre quotidien gratuit
- 🛍️ Boutique complète

### 🔊 Audio
- 🎵 Sons de gameplay
- 🗣️ Voix de personnages
- 🔊 Volume ajustable

## 🌐 URLs

- **Serveur** : `http://localhost:5000`
- **Admin Panel** : `http://localhost:5000/admin`
- **Health Check** : `http://localhost:5000/health`
- **API Docs** : `http://localhost:5000/`

## 📂 Structure du Projet

```
elmundo/
├── server.py           # Serveur Flask + Socket.IO
├── client.py           # Client Pygame
├── setup.py            # Script de configuration
├── start.bat           # Démarrage Windows
├── start.sh            # Démarrage Linux/Mac
├── requirements.txt    # Dépendances Python
├── .env               # Configuration (GÉNÉRÉ)
├── config.ini         # Config client (GÉNÉRÉ)
├── logs/              # Logs serveur
├── backups/           # Backups automatiques DB
└── sounds/            # Fichiers audio
```

## 🔧 Configuration

### Variables d'Environnement (.env)

```bash
SECRET_KEY=...              # Clé secrète Flask
ADMIN_USERNAME=...          # Username admin
ADMIN_PASSWORD=...          # Password admin
ALLOWED_ORIGINS=...         # Domaines autorisés
HOST=0.0.0.0               # Host serveur
PORT=5000                  # Port serveur
FLASK_ENV=production       # Environnement
```

### Configuration Client (config.ini)

```ini
[Network]
server_url = http://localhost:5000
connection_timeout = 10

[Audio]
master_volume = 0.7
sfx_enabled = true

[Game]
show_fps = false
particle_effects = true
```

## 🎮 Contrôles

### En Jeu
- **WASD / Flèches** : Déplacement
- **ESPACE** : Tir / Capacité spéciale
- **ÉCHAP** : Quitter la partie / Menu

### Menu
- **Clic gauche** : Sélection
- **Molette** : Scroll (boutique, personnages)

## 📊 Personnages

| Personnage | HP | Dégâts | Vitesse | Capacité |
|------------|-----|--------|---------|----------|
| Genviève | 300 | 30 | 3.5 | Normal |
| Jacob | 350 | 35 | 3.0 | Normal |
| Thimothée | 250 | 40 | 4.5 | Normal |
| Jacinthe | 280 | 25 | 3.0 | Téléportation |
| Sensei | 320 | 38 | 3.2 | Normal |
| W Goel | 300 | 32 | 3.3 | Normal |
| Lexy | 280 | 36 | 4.0 | Normal |
| Mohammed | 400 | 28 | 2.5 | Normal |
| Louis-Philippe | 330 | 34 | 3.1 | Normal |

**Note :** Les stats sont multipliées par le niveau de boost (x1, x2, x3)

## 🔒 Sécurité

✅ Pas de credentials par défaut
✅ CORS strictement configuré
✅ Rate limiting sur toutes les routes
✅ Validation complète des inputs
✅ Passwords hashés avec bcrypt
✅ Sessions sécurisées
✅ Logs séparés (info/erreur)

## 🐛 Dépannage

### Le serveur ne démarre pas

```bash
# Vérifier les logs
cat logs/errors.log

# Réinitialiser la configuration
rm .env
python setup.py
```

### Impossible de se connecter

1. Vérifier que le serveur est lancé
2. Vérifier l'URL dans `config.ini`
3. Vérifier les CORS dans `.env`
4. Tester : `curl http://localhost:5000/health`

### Erreur "Module not found"

```bash
# Réinstaller les dépendances
pip install --force-reinstall -r requirements.txt
```

### Base de données corrompue

```bash
# Restaurer un backup
cp backups/elmundo_YYYYMMDD_HHMMSS.db elmundo.db
```

## 📚 Documentation Complète

Pour le déploiement en production, consultez **DEPLOY_GUIDE.md**

## 🎵 Sons (Optionnel)

Placez vos fichiers audio (.wav) dans le dossier `sounds/` :

```
sounds/
├── click.wav
├── shoot.wav
├── hit.wav
├── kill.wav
├── victory.wav
└── ... (voir SOUND_FILES dans client.py)
```

Le jeu fonctionne sans sons, ils sont optionnels.

## 📈 Monitoring

### Health Check
```bash
curl http://localhost:5000/health
```

**Réponse :**
```json
{
  "status": "healthy",
  "database": "healthy",
  "active_games": 2,
  "queue": 1
}
```

### Logs en Temps Réel
```bash
# Tous les logs
tail -f logs/elmundo.log

# Erreurs uniquement
tail -f logs/errors.log

# Filtrer
grep ERROR logs/errors.log
```

## 🆘 Support

**En cas de problème :**

1. Vérifier les logs : `logs/errors.log`
2. Tester le health check : `/health`
3. Vérifier `.env` et `config.ini`
4. Redémarrer le serveur

**Commandes utiles :**

```bash
# Voir les processus Python
ps aux | grep python

# Tuer le serveur
pkill -f server.py

# Nettoyer les fichiers temporaires
rm -rf __pycache__ *.pyc
```

## 📄 Licence

Ce projet est fourni tel quel, sans garantie.

## 🙏 Crédits

Développé avec Flask, Socket.IO et Pygame.

---

**Bon jeu ! 🎮**

*Pour des questions ou des problèmes, consultez les logs et le guide de déploiement.*