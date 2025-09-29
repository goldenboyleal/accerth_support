import mysql.connector
from dotenv import load_dotenv
import os

load_dotenv()

MYSQL_CONFIG = {
    'host': os.getenv('MYSQL_HOST'),
    'user': os.getenv('MYSQL_USER'),
    'password': os.getenv('MYSQL_PASSWORD'),
    'database': os.getenv('MYSQL_DATABASE')
}

def criar_tabela_usuarios():
    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS usuarios (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) NOT NULL UNIQUE,
                senha VARCHAR(255) NOT NULL,
                unidade VARCHAR(255) NOT NULL,
                is_admin BOOLEAN DEFAULT FALSE
            ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
        ''')
        conn.commit()
        cursor.close()
        conn.close()
        print("✅ Tabela 'usuarios' criada com sucesso.")
    except mysql.connector.Error as e:
        print("❌ Erro ao criar tabela 'usuarios':", e)

if __name__ == '__main__':
    criar_tabela_usuarios()