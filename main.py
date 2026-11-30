from fastapi import FastAPI, HTTPException, Depends, status
from pydantic import BaseModel
import hashlib
import sqlite3
from typing import Optional

app = FastAPI(title="Nezia API")
DB_PATH = "nezia_users.db"

# Modèles de données pour l'API
class InscriptionRequest(BaseModel):
    username: str
    email: str
    password: str
    subscription_level: str = "Gratuit"

class ConnexionRequest(BaseModel):
    identifiant: str
    password: str

class ImageRequest(BaseModel):
    prompt: str

# --- Logique Base de Données ---
def hacher_mot_de_passe(mot_de_passe: str) -> str:
    return hashlib.sha256(mot_de_passe.encode("utf-8")).hexdigest()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()

@app.on_event("startup")
def startup_event():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                subscription_level TEXT NOT NULL DEFAULT 'Gratuit',
                images_used INTEGER NOT NULL DEFAULT 0
            )
        """)

# --- Routes API ---
@app.post("/inscrire")
def inscrire(payload: InscriptionRequest, db: sqlite3.Connection = Depends(get_db)):
    if payload.subscription_level not in ["Gratuit", "Premium", "VIP"]:
        raise HTTPException(status_code=400, detail="Niveau d'abonnement invalide.")
    try:
        db.execute(
            "INSERT INTO users (username, email, password_hash, subscription_level) VALUES (?, ?, ?, ?)",
            (payload.username.strip(), payload.email.strip().lower(), hacher_mot_de_passe(payload.password), payload.subscription_level)
        )
        db.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Utilisateur ou email déjà existant.")
    return {"message": "Compte créé avec succès."}

@app.post("/connecter")
def connecter(payload: ConnexionRequest, db: sqlite3.Connection = Depends(get_db)):
    identifiant = payload.identifiant.strip().lower()
    pwd_hash = hacher_mot_de_passe(payload.password)
    curseur = db.execute(
        "SELECT id, username, email, subscription_level, images_used FROM users WHERE (username = ? OR email = ?) AND password_hash = ?",
        (identifiant, identifiant, pwd_hash)
    )
    user = curseur.fetchone()
    if not user:
        raise HTTPException(status_code=401, detail="Identifiants incorrects.")
    return dict(user)

@app.post("/generer-image")
def generer_image(user_id: int, payload: ImageRequest, db: sqlite3.Connection = Depends(get_db)):
    user = db.execute("SELECT subscription_level, images_used FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé.")
    
    limits = {"Gratuit": 3, "Premium": 50, "VIP": None}
    limit = limits.get(user["subscription_level"])
    
    if limit is not None and user["images_used"] >= limit:
        raise HTTPException(status_code=403, detail="Limite d'images atteinte.")
        
    nouveau_total = user["images_used"] + 1
    db.execute("UPDATE users SET images_used = ? WHERE id = ?", (nouveau_total, user_id))
    db.commit()
    return {"status": "Succès", "image_prompt": payload.prompt, "total_utilisees": nouveau_total}

@app.post("/studio-vip/acceder")
def acceder_studio_vip(user_id: int, db: sqlite3.Connection = Depends(get_db)):
    user = db.execute("SELECT subscription_level, username FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user or user["subscription_level"] != "VIP":
        raise HTTPException(status_code=403, detail="Accès réservé aux membres VIP.")
    
    # Simulation du traitement Studio
    return {
        "status": "Studio VIP autorisé",
        "message": f"Traitement audio/vidéo lancé pour {user['username']}.",
        "video_url": "video_finale_generee.mp4"
    }