import sqlite3
import os
from datetime import datetime, timedelta

# Definição do caminho do banco de dados no workspace
DB_PATH = os.path.join(os.path.dirname(__file__), "imortal.db")

def init_db():
    print(f"[DB] Inicializando Banco de Dados em: {DB_PATH}")
    
    # Conecta ou cria o arquivo do banco
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Ativa suporte a Foreign Keys no SQLite
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # 1. Tabela de Usuários (Normalizada)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 2. Tabela de Assinaturas (Normalizada - Relacionamento 1:1 ou 1:N com histórico)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS subscriptions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        tier TEXT CHECK(tier IN ('standard', 'premium')) NOT NULL,
        status TEXT CHECK(status IN ('active', 'expired', 'canceled')) NOT NULL,
        expires_at TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)
    
    # 3. Tabela de Repositórios (Módulo DEVSIDE)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS repositories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT NOT NULL,
        code_template TEXT NOT NULL,
        is_premium_only INTEGER CHECK(is_premium_only IN (0, 1)) DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    conn.commit()
    conn.close()
    print("[DB] Tabelas normalizadas criadas com sucesso.")

def populate_mock_data():
    conn = sqlite3.connect(DB_PATH)
    # O gerenciador de contexto 'with' gerencia a transação de forma atômica
    with conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON;")
        
        # Se qualquer uma destas operações falhar, NADA é alterado no arquivo físico
        cursor.execute("DELETE FROM subscriptions;")
        cursor.execute("DELETE FROM users;")
        cursor.execute("DELETE FROM repositories;")
        
        # 1. Inserir Usuários (Premium e Standard)
        # Senhas fictícias hashificadas
        cursor.execute("""
        INSERT INTO users (username, email, password_hash)
        VALUES ('Rafael Premium', 'rafael.premium@orbesystems.com.br', 'pbkdf2:sha256:100000$mock_hash_premium')
        """)
        premium_user_id = cursor.lastrowid
        
        cursor.execute("""
        INSERT INTO users (username, email, password_hash)
        VALUES ('Visitante Standard', 'visitor@orbesystems.com.br', 'pbkdf2:sha256:100000$mock_hash_standard')
        """)
        standard_user_id = cursor.lastrowid
        
        # 2. Inserir Assinaturas vinculadas aos Usuários (Normalizado)
        expires_premium = (datetime.now() + timedelta(days=365)).strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute("""
        INSERT INTO subscriptions (user_id, tier, status, expires_at)
        VALUES (?, 'premium', 'active', ?)
        """, (premium_user_id, expires_premium))
        
        cursor.execute("""
        INSERT INTO subscriptions (user_id, tier, status, expires_at)
        VALUES (?, 'standard', 'active', NULL)
        """, (standard_user_id,))
        
        # 3. Inserir primeiro repositório no DEVSIDE (Premium only para usar, mas público para ver)
        cursor.execute("""
        INSERT INTO repositories (name, description, code_template, is_premium_only)
        VALUES (
            'ATMega328P Smart Thermostat Controller',
            'Controle completo de temperatura analógica com leitura estocástica de A0, saída PWM no pino 9 e protocolo de depuração Serial de 9600 bps. Totalmente verificado formalmente com Z3.',
            '{"project":"SmartThermostat","target":"atmega328p","clock_hz":16000000,"declarations":[{"name":"TEMP_PIN","type":"const_int","initial_value":0,"value":0},{"name":"HEATER_PWM","type":"const_int","initial_value":9,"value":9}],"setup":["pin_mode(TEMP_PIN, INPUT)","pin_mode(HEATER_PWM, OUTPUT)","serial_begin(9600)"],"loop":["sensor_read(TEMP_PIN)","pwm_write(HEATER_PWM, 128)","serial_print(\\"System verified\\")","delay_ms(500)"],"assertions":[]}',
            1
        )
        """)
        
    # O fechamento da conexão fica fora do bloco de transação
    conn.close()
    print("[DB] Dados fictícios populados com segurança atômica.")

def verify_saved_data():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Query relacionando Usuários e Assinaturas (Junção normalizada)
    cursor.execute("""
    SELECT u.id, u.username, u.email, s.tier, s.status, s.expires_at 
    FROM users u
    LEFT JOIN subscriptions s ON u.id = s.user_id
    """)
    users = cursor.fetchall()
    
    print("\n--- USUÁRIOS E STATUS DE ASSINATURA SALVOS ---")
    for u in users:
        print(f"ID: {u[0]} | Nome: {u[1]} | Email: {u[2]} | Nível: {u[3].upper()} | Status: {u[4]} | Expiração: {u[5] or 'N/A'}")
        
    cursor.execute("SELECT id, name, is_premium_only FROM repositories")
    repos = cursor.fetchall()
    print("\n--- REPOSITÓRIOS CADASTRADOS (DEVSIDE) ---")
    for r in repos:
        nivel_acesso = "Premium Only" if r[2] == 1 else "Livre"
        print(f"ID: {r[0]} | Repositório: {r[1]} | Acesso p/ Uso: {nivel_acesso}")
    
    conn.close()

if __name__ == "__main__":
    init_db()
    populate_mock_data()
    verify_saved_data()
