import mysql.connector
import bcrypt
from dotenv import load_dotenv
import os

load_dotenv()

MYSQL_CONFIG = {
    'host': os.getenv('MYSQL_HOST'),
    'user': os.getenv('MYSQL_USER'),
    'password': os.getenv('MYSQL_PASSWORD'),
    'database': os.getenv('MYSQL_DATABASE')
}

unidades = [
    ('admin', 'Admin', True),
    ('accerth', 'Accerth', False),
    ('ediman_am', 'EDIMAN - AM', False),
    ('girp', 'Girp', False),
    ('pea_manaus', 'PEA - Manaus', False),
    ('reduc', 'Reduc', False),
    ('ute_canoas', 'UTE Canoas', False),
    ('ute_cubatao', 'UTE Cubatão', False),
    ('ute_edisen', 'UTE Edisen', False),
    ('ute_ibirite', 'UTE Ibirité', False),
    ('ute_juiz_de_fora', 'UTE Juiz de Fora', False),
    ('ute_macae', 'UTE Macaé', False),
    ('ute_nova_piratininga', 'UTE Nova Piratininga', False),
    ('ute_seropedica', 'UTE Seropédica', False),
    ('ute_termobahia', 'UTE Termobahia', False),
    ('ute_termoceara', 'UTE Termoceará', False),
    ('ute_termorio', 'UTE Termorio', False),
    ('ute_tres_lagoas', 'UTE Três Lagoas', False),
    ('ute_vale_do_acu', 'UTE Vale do Açú', False)
]

def criar_usuarios():
    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()

        # Criar a tabela de usuários, se não existir
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS usuarios (
                username VARCHAR(50) PRIMARY KEY,
                senha TEXT NOT NULL,
                unidade VARCHAR(100) NOT NULL,
                is_admin BOOLEAN NOT NULL
            )
        ''')

        # Inserir usuários
        for username, unidade, is_admin in unidades:
            # Verificar se o usuário já existe
            cursor.execute('SELECT username FROM usuarios WHERE username = %s', (username,))
            if cursor.fetchone():
                print(f"Usuário {username} já existe, pulando...")
                continue
            
            # Gerar hash da senha
            senha = 'Accerth159ti!'  # Substitua por senhas seguras
            senha_hash = bcrypt.hashpw(senha.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            
            # Inserir usuário no banco
            try:
                cursor.execute('''
                    INSERT INTO usuarios (username, senha, unidade, is_admin)
                    VALUES (%s, %s, %s, %s)
                ''', (username, senha_hash, unidade, is_admin))
                print(f"Usuário {username} criado com sucesso!")
            except mysql.connector.errors.IntegrityError as e:
                print(f"Erro ao criar usuário {username}: {e}")

        conn.commit()
        cursor.close()
        conn.close()
        print("✅ Todos os usuários foram processados com sucesso.")

    except mysql.connector.Error as e:
        print(f"❌ Erro ao conectar ao banco de dados: {e}")

if __name__ == '__main__':
    criar_usuarios()