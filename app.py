from flask import Flask, jsonify, render_template, request, redirect, url_for, session, flash
from functools import wraps
import mysql.connector
import serial

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# Configuration du port série
SERIAL_PORT = 'COM3'  # Remplacez par le port correct
BAUD_RATE = 9600  # Assurez-vous que cela correspond à la configuration de votre Arduino

# Initialisation de la connexion série
try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    print("Connexion série initialisée avec succès.")
except serial.SerialException as e:
    print(f"Erreur de connexion série : {e}")
    ser = None

# Connexion à la base de données MySQL
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",  # Remplacez par votre utilisateur MySQL
        password="",  # Remplacez par le mot de passe de votre base de données MySQL
        database="users_db"
    )

# Fonction pour récupérer un utilisateur par son nom d'utilisateur
def get_user_by_username(username):
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
    user = cursor.fetchone()
    db.close()
    return user

# Fonction pour lire les données du capteur depuis le port série
def get_sensor_data():
    global ser
    try:
        if ser and ser.isOpen():
            # Lire une ligne depuis le port série
            line = ser.readline().decode('utf-8').strip()
            print(f"Données reçues : {line}")

            if line:
                try:
                    # Vérification du format et nettoyage des données
                    if "Temp:" in line and "Hum:" in line:
                        # Nettoyage de la ligne pour extraire la température et l'humidité
                        line = line.replace("Temp:", "").replace("Hum:", "")
                        # Assurez-vous qu'il n'y a pas de valeurs vides ou incorrectes
                        if ',' in line:
                            temperature, humidity = map(float, line.split(','))
                            return {'temperature': temperature, 'humidity': humidity}
                        else:
                            print(f"Format inattendu de la ligne : {line}")
                            return {'temperature': None, 'humidity': None}
                    else:
                        print(f"Données dans un format inattendu : {line}")
                        return {'temperature': None, 'humidity': None}
                except ValueError:
                    print(f"Erreur de conversion des données : {line}")
                    return {'temperature': None, 'humidity': None}

        return {'temperature': None, 'humidity': None}  # Valeurs par défaut
    except serial.SerialException as e:
        print(f"Erreur série : {e}")
        return {'temperature': None, 'humidity': None}
    except Exception as e:
        print(f"Erreur lors de la lecture du capteur : {e}")
        return {'temperature': None, 'humidity': None}

# Décorateur pour vérifier si l'utilisateur est connecté
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'logged_in' not in session or not session['logged_in']:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


# Page d'accueil : redirection basée sur le rôle
@app.route('/')
@login_required
def index():
    role = session.get('role')
    if role == 'admin':
        return redirect(url_for('admin_dashboard'))
    else:
        return redirect(url_for('user_dashboard'))

# Dashboard utilisateur
@app.route('/user_dashboard')
@login_required
def user_dashboard():
    sensor_data = get_sensor_data()
    return render_template('user_dashboard.html', data=sensor_data)

# Dashboard administrateur
@app.route('/admin_dashboard')
@login_required
def admin_dashboard():
    return render_template('admin_dashboard.html')

# Récupérer les données du capteur
@app.route('/data', methods=['GET'])
@login_required
def data():
    sensor_data = get_sensor_data()
    if sensor_data['temperature'] is not None and sensor_data['humidity'] is not None:
        return jsonify(sensor_data)
    else:
        return jsonify({'error': 'Impossible de lire les données du capteur.'})

# Page de connexion
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = get_user_by_username(username)
        if user and user['password'] == password:
            session['logged_in'] = True
            session['username'] = username
            session['role'] = user['role']
            return redirect(url_for('index'))
        else:
            flash('Identifiants invalides.')
            return redirect(url_for('login'))
    return render_template('login.html')

# Page de déconnexion
@app.route('/logout')
@login_required
def logout():
    session.pop('logged_in', None)
    session.pop('username', None)
    session.pop('role', None)
    flash('Déconnecté avec succès.')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)