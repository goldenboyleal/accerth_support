from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import smtplib
from email.mime.text import MIMEText
import mysql.connector
from datetime import datetime, timedelta
from dotenv import load_dotenv
import os
import bcrypt
from flask_session import Session
import unicodedata
import re
import os.path
import json

app = Flask(__name__, static_url_path='/suportetiaccerth/static', static_folder='static')

# Configurações do Flask-Session
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'sua_chave_secreta_aqui')
app.config['SESSION_TYPE'] = 'filesystem'
Session(app)

# Carregar variáveis de ambiente do arquivo .env
load_dotenv()

# Configurações do MySQL
MYSQL_CONFIG = {
    'host': os.getenv('MYSQL_HOST'),
    'user': os.getenv('MYSQL_USER'),
    'password': os.getenv('MYSQL_PASSWORD'),
    'database': os.getenv('MYSQL_DATABASE')
}

# Configurações do e-mail
EMAIL_REMETENTE = os.getenv('EMAIL_REMETENTE')
SENHA_EMAIL = os.getenv('SENHA_EMAIL')
SMTP_SERVER = 'smtp.office365.com'
SMTP_PORT = 587

# Diretório para uploads
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Lista de unidades
UNIDADES = [
    'Accerth', 'EDIMAN -AM', 'GIRP', 'PEA - Manaus', 'REDUC',
    'UTE Canoas', 'UTE Cubatão', 'UTE Edisen', 'UTE Ibirité',
    'UTE Juiz de Fora', 'UTE Macaé', 'UTE Nova Piratininga',
    'UTE Seropédica', 'UTE Termobahia', 'UTE Termoceará',
    'UTE Termorio', 'UTE Três Lagoas', 'UTE Vale do Açú'
]

# Limites de tempo por prioridade (em horas)
PRIORITY_DEADLINES = {
    'Baixa': 48,
    'Média': 24,
    'Alta': 2
}

# Função para normalizar strings
def normalize_string(s):
    if not s:
        return 'pendente'
    s = ''.join(c for c in unicodedata.normalize('NFD', s)
                if unicodedata.category(c) != 'Mn')
    s = re.sub(r'\s+', '-', s.lower())
    return s

# Inicializar o banco de dados MySQL
def init_db():
    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()

        # Criar tabela chamados se não existir
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS chamados (
                id INT AUTO_INCREMENT PRIMARY KEY,
                email_usuario VARCHAR(255) NOT NULL,
                solicitante VARCHAR(255) NOT NULL,
                prioridade VARCHAR(50) NOT NULL,
                titulo VARCHAR(255) NOT NULL,
                localidade VARCHAR(255) NOT NULL,
                descricao TEXT NOT NULL,
                setor VARCHAR(50) NOT NULL,
                data_criacao DATETIME NOT NULL,
                status VARCHAR(50) DEFAULT 'Pendente',
                responsavel VARCHAR(255),
                solucao TEXT,
                anexo VARCHAR(255),
                start_time DATETIME,
                paused BOOLEAN DEFAULT FALSE,
                total_attendance_time INT DEFAULT 0,
                deadline_time DATETIME,
                alert_sent BOOLEAN DEFAULT FALSE,
                data_conclusao DATETIME
            ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
        ''')
        # Verificar e adicionar colunas ausentes em chamados
        required_columns = [
            ('email_usuario', 'VARCHAR(255) NOT NULL'),
            ('solicitante', 'VARCHAR(255) NOT NULL'),
            ('prioridade', 'VARCHAR(50) NOT NULL'),
            ('titulo', 'VARCHAR(255) NOT NULL'),
            ('localidade', 'VARCHAR(255) NOT NULL'),
            ('descricao', 'TEXT NOT NULL'),
            ('setor', 'VARCHAR(50) NOT NULL'),
            ('data_criacao', 'DATETIME NOT NULL'),
            ('status', 'VARCHAR(50) DEFAULT "Pendente"'),
            ('responsavel', 'VARCHAR(255)'),
            ('solucao', 'TEXT'),
            ('anexo', 'VARCHAR(255)'),
            ('start_time', 'DATETIME'),
            ('paused', 'BOOLEAN DEFAULT FALSE'),
            ('total_attendance_time', 'INT DEFAULT 0'),
            ('deadline_time', 'DATETIME'),
            ('alert_sent', 'BOOLEAN DEFAULT FALSE'),
            ('data_conclusao', 'DATETIME')
        ]
        for column_name, column_def in required_columns:
            cursor.execute(f"SHOW COLUMNS FROM chamados LIKE '{column_name}'")
            if not cursor.fetchone():
                cursor.execute(f"ALTER TABLE chamados ADD COLUMN {column_name} {column_def}")
                print(f"✅ Adicionada coluna {column_name} à tabela chamados")

        # Criar tabela usuarios se não existir
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS usuarios (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) NOT NULL UNIQUE,
                senha VARCHAR(255) NOT NULL,
                unidade VARCHAR(255) NOT NULL,
                is_admin BOOLEAN DEFAULT FALSE
            ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
        ''')

        # Criar tabela inventory se não existir
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS inventory (
                id INTEGER PRIMARY KEY AUTO_INCREMENT,
                user VARCHAR(255) NOT NULL,
                property VARCHAR(255) NOT NULL,
                serial_number VARCHAR(100) NOT NULL,
                location VARCHAR(255) NOT NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'Funcionando',
                type ENUM('Notebook', 'Monitor') NOT NULL
            ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
        ''')

        # Verificar se a tabela usuarios está vazia
        cursor.execute('SELECT COUNT(*) AS count FROM usuarios')
        user_count = cursor.fetchone()[0]

        # Se a tabela estiver vazia, criar usuários padrão
        if user_count == 0:
            users = [
                ('Admin', '$2b$12$eCN8OBvD9.7027MdqhAxpeJh9gk.wAbo0LhOf8ZlLdef2WLfg33ZW', 'Accerth', True),
                ('accerth', '$2b$12$cGMxWlLRTHHJEAnLXu3ecuUurI3Scs5jnQue62Gvud..4On9Swx6.', 'Accerth', False),
                ('ediman_am', '$2b$12$dS8gWEKG9wxguzxOxpKl7.3ZGCrhqo0XKfR5sGoBc1oYVg8waPLsO', 'EDIMAN -AM', False),
                ('girp', '$2b$12$CvITHThky0QaxS9aaFmQTOqWfp1ox9cxz/7vqQt2K0yOkcI0eEltK', 'GIRP', False),
                ('pea_manaus', '$2b$12$QyWHwJdkali8DX9IKAoPV.ghFh9tzeHjDjitdHi/.IMA8LHQhMnb2', 'PEA - Manaus', False),
                ('reduc', '$2b$12$m56g/vlvWvBhplqfy3tDsOH.Mb9kJZ21Jx2lSTYgpMz2ZPmGyu/v2', 'REDUC', False),
                ('ute_canoas', '$2b$12$oIUODd1QerZNLHNluirNuuq/mRnuXID1eGhAr3bdGtM69cb4Fykf2', 'UTE Canoas', False),
                ('ute_cubatão', '$2b$12$elW0sx8NoX3RZd8khOPWPeYjifmeLIMUspTbl6WqGWtTe8E22MkTq', 'UTE Cubatão', False),
                ('ute_edisen', '$2b$12$Pg2TaTbPyRQ1ISljH6OFDOYd9HADa5fIZBq2HJY.c8OFF9InKTcZe', 'UTE Edisen', False),
                ('ute_ibirité', '$2b$12$IqP98bA6X7hfQNM6ij3rkOOrkUG.MgDBLWoIqHwNZiVF7Nfq6qbp.', 'UTE Ibirité', False),
                ('ute_juiz_de_fora', '$2b$12$RB33iSKmcTj1Uv1HxLd42O74AofiNw9.8W7/h0z68rcvxBgGgX0R6', 'UTE Juiz de Fora', False),
                ('ute_macaé', '$2b$12$WAcn5J4GpUnkGXUnjTlORuJNkR0k7.FYjAnpsvmyaOSqebe9fobAy', 'UTE Macaé', False),
                ('ute_nova_piratininga', '$2b$12$.h3IBGueT0ANke2wpPV/FuMApUE7SU3chBW//uJRgX5wAv85rMlCG', 'UTE Nova Piratininga', False),
                ('ute_seropédica', '$2b$12$eDMOSWNmIZRZWHCAMM1WY.LX92dlD.svD5nkqq6IZdG0FE8LhK71G', 'UTE Seropédica', False),
                ('ute_termobahia', '$2b$12$c3zhvt0ZOq4eleH/CGNHOekmjzdJzARmWtNYN4qVueJlRDOuHDRqi', 'UTE Termobahia', False),
                ('ute_termoceará', '$2b$12$yJacqkDggWRRbldkFzADxO.d89ubj4ryBEKq1YnQyAB8pQb0BP1tO', 'UTE Termoceará', False),
                ('ute_termorio', '$2b$12$g6SzwLHgWOg3pkx0p5eS1OUad7SU35JfhN5a4CHjbozwoIILAbh5i', 'UTE Termorio', False),
                ('ute_três_lagoas', '$2b$12$EVubUc8KVvywQ/fDhcBgquWBjzuODsp3uwdHBQL1u2Myqt1v5aEi6', 'UTE Três Lagoas', False),
                ('ute_vale_do_açu', '$2b$12$GhHZVu/d31wE16lCh1lHp.u1yf7eb7r5eSgUVoer1EZ6fI/mFBNYy', 'UTE Vale do Açú', False)
            ]
            for username, senha, unidade, is_admin in users:
                cursor.execute('''
                    INSERT INTO usuarios (username, senha, unidade, is_admin)
                    VALUES (%s, %s, %s, %s)
                ''', (username, senha, unidade, is_admin))
            print("✅ Usuários padrão criados: Admin e um por unidade")

        conn.commit()
        cursor.close()
        conn.close()
        print("✅ Banco de dados inicializado com sucesso.")
    except mysql.connector.Error as e:
        print(f"❌ Erro ao inicializar o banco de dados: {e}")
        raise

# Função para envio de e-mail
def enviar_email(destinatarios, assunto, corpo, reply_to=None):
    msg = MIMEText(corpo)
    msg['Subject'] = assunto
    msg['From'] = f"Accerth Suporte <{EMAIL_REMETENTE}>"
    msg['To'] = ", ".join(destinatarios)
    if reply_to:
        msg['Reply-To'] = reply_to
    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_REMETENTE, SENHA_EMAIL)
            server.sendmail(EMAIL_REMETENTE, destinatarios, msg.as_string())
        print("✅ E-mail enviado com sucesso.")
    except Exception as e:
        print(f"❌ Erro ao enviar e-mail: {e}")

# Verificar prazos e enviar alertas
def check_deadlines():
    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM chamados WHERE status = 'Pendente' AND deadline_time IS NOT NULL")
        chamados_pendentes = cursor.fetchall()
        now = datetime.now()

        for chamado in chamados_pendentes:
            deadline = chamado['deadline_time']
            half_deadline = chamado['data_criacao'] + timedelta(hours=PRIORITY_DEADLINES[chamado['prioridade']] / 2)
            if now >= half_deadline and not chamado.get('alert_sent', False):
                assunto = f"[#{chamado['id']}][{chamado['prioridade']}] Aviso: Chamado Pendente na Metade do Prazo"
                corpo = f"""
Aviso: O chamado #{chamado['id']} está pendente e atingiu a metade do prazo limite para início do atendimento.
Prioridade: {chamado['prioridade']}
Título: {chamado['titulo']}
Solicitante: {chamado.get('solicitante', 'Não informado')}
Localidade: {chamado['localidade']}
Prazo Limite: {chamado.get('deadline_time', 'Não definido')}
Por favor, inicie o atendimento deste chamado o quanto antes.

Atenciosamente,
Equipe de Suporte TI - Accerth
"""
                enviar_email(['suporteti@accerth.com'], assunto, corpo)
                cursor.execute("UPDATE chamados SET alert_sent = TRUE WHERE id = %s", (chamado['id'],))
                conn.commit()
                print(f"✅ E-mail de alerta enviado para chamado #{chamado['id']} (pendente, prioridade: {chamado['prioridade']})")

        cursor.execute("SELECT * FROM chamados WHERE status = 'Em Atendimento' AND deadline_time IS NOT NULL")
        chamados_em_atendimento = cursor.fetchall()
        for chamado in chamados_em_atendimento:
            deadline = chamado['deadline_time']
            half_deadline = chamado['data_criacao'] + timedelta(hours=PRIORITY_DEADLINES[chamado['prioridade']] / 2)
            if now >= half_deadline and not chamado.get('alert_sent', False):
                assunto = f"[#{chamado['id']}][{chamado['prioridade']}] Aviso: Prazo do Chamado se Aproximando"
                corpo = f"""
Aviso: O chamado #{chamado['id']} está na metade do prazo limite para resolução.
Prioridade: {chamado['prioridade']}
Título: {chamado['titulo']}
Solicitante: {chamado.get('solicitante', 'Não informado')}
Localidade: {chamado['localidade']}
Prazo Limite: {chamado.get('deadline_time', 'Não definido')}
Por favor, priorize a resolução deste chamado.

Atenciosamente,
Equipe de Suporte TI - Accerth
"""
                enviar_email(['suporteti@accerth.com'], assunto, corpo)
                cursor.execute("UPDATE chamados SET alert_sent = TRUE WHERE id = %s", (chamado['id'],))
                conn.commit()
                print(f"✅ E-mail de alerta enviado para chamado #{chamado['id']} (em atendimento, prioridade: {chamado['prioridade']})")

        cursor.close()
        conn.close()
    except mysql.connector.Error as e:
        print(f"❌ Erro ao verificar prazos: {e}")

# Função para verificar login
def verificar_usuario(username, senha):
    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM usuarios WHERE username = %s', (username,))
        usuario = cursor.fetchone()
        cursor.close()
        conn.close()
        if usuario and bcrypt.checkpw(senha.encode('utf-8'), usuario['senha'].encode('utf-8')):
            return usuario
        return None
    except mysql.connector.Error as e:
        print(f"❌ Erro ao verificar usuário: {e}")
        return None

# Rotas Flask
@app.route('/suportetiaccerth/')
def index():
    if 'username' in session:
        print(f"Usuário {session['username']} logado, renderizando index.html com estado logado, unidade: {session.get('unidade')}")
        return render_template('index.html', unidades=UNIDADES, user=session.get('username'), is_admin=session.get('is_admin'), unidade=session.get('unidade'), lang=session.get('language', 'pt'))
    print("Nenhum usuário logado, renderizando index.html")
    return render_template('index.html', unidades=UNIDADES, user=None, is_admin=False, lang=session.get('language', 'pt'))

@app.route('/suportetiaccerth/sobre')
def sobre():
    if 'username' in session:
        print(f"Usuário {session['username']} logado, renderizando sobre.html com estado logado, unidade: {session.get('unidade')}")
        return render_template('sobre.html', user=session.get('username'), is_admin=session.get('is_admin'), unidade=session.get('unidade'), lang=session.get('language', 'pt'))
    print("Nenhum usuário logado, renderizando sobre.html")
    return render_template('sobre.html', user=None, is_admin=False, lang=session.get('language', 'pt'))

@app.route('/suportetiaccerth/login', methods=['GET', 'POST'])
def login():
    if 'username' in session:
        print(f"Usuário {session['username']} já logado, redirecionando para /, unidade: {session.get('unidade')}")
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        usuario = verificar_usuario(username, password)
        if usuario:
            session['username'] = usuario['username']
            session['unidade'] = 'Accerth' if usuario['is_admin'] else usuario['unidade']
            session['is_admin'] = usuario['is_admin']
            session['language'] = 'pt'  # Definir idioma padrão
            print(f"Login bem-sucedido para {username}, is_admin: {usuario['is_admin']}, unidade: {session['unidade']}")
            flash('Login realizado com sucesso!', 'success')
            return redirect(url_for('index'))
        else:
            print(f"Falha no login para {username}")
            flash('Usuário ou senha inválidos.', 'error')
            return redirect(url_for('login'))

    print("Renderizando página de login")
    return render_template('login.html', lang=session.get('language', 'pt'))

@app.route('/suportetiaccerth/logout')
def logout():
    print(f"Sessão antes do logout: {session}")
    session.clear()
    print(f"Sessão após logout: {session}")
    flash('Você saiu com sucesso.', 'success')
    return redirect(url_for('index'))

@app.route('/suportetiaccerth/meus_chamados')
def meus_chamados():
    if 'username' not in session:
        print("Nenhum usuário logado, redirecionando para /login")
        flash('Por favor, faça login para acessar seus chamados.', 'error')
        return redirect(url_for('login'))

    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)
        if session.get('is_admin'):
            return render_template('meus_chamados.html', unidade=session['unidade'], is_admin=session.get('is_admin'), unidades=UNIDADES, chamados=[], lang=session.get('language', 'pt'))
        else:
            cursor.execute('SELECT * FROM chamados WHERE localidade = %s ORDER BY data_criacao DESC', (session['unidade'],))
            print(f"Consulta de chamados para usuário {session['username']}, unidade: {session['unidade']}")
            chamados = cursor.fetchall()
            for chamado in chamados:
                chamado['prioridade_normalized'] = normalize_string(chamado['prioridade'])
                chamado['status_normalized'] = normalize_string(chamado['status'] if chamado['status'] else 'Pendente')
            cursor.close()
            conn.close()
            return render_template('meus_chamados.html', chamados=chamados, unidade=session['unidade'], is_admin=session.get('is_admin'), unidades=UNIDADES, lang=session.get('language', 'pt'))
    except mysql.connector.Error as e:
        print(f"❌ Erro ao consultar chamados: {e}")
        flash('Erro ao carregar chamados.', 'error')
        return render_template('meus_chamados.html', chamados=[], unidade=session['unidade'], is_admin=session.get('is_admin'), unidades=UNIDADES, lang=session.get('language', 'pt'))

@app.route('/suportetiaccerth/abrir_chamado')
def abrir_chamado():
    if 'username' not in session:
        print("Nenhum usuário logado, redirecionando para /login")
        flash('Por favor, faça login para abrir um chamado.', 'error')
        return redirect(url_for('login'))
    unidade = 'Accerth' if session.get('is_admin') else session.get('unidade')
    print(f"Renderizando abrir_chamado para usuário {session['username']}, unidade: {unidade}")
    return render_template('chamado.html', unidade=unidade, departamento='TI', lang=session.get('language', 'pt'))

@app.route('/suportetiaccerth/enviar_chamado', methods=['POST'])
def enviar_chamado():
    if 'username' not in session:
        print("Nenhum usuário logado, redirecionando para /login")
        flash('Por favor, faça login para abrir um chamado.', 'error')
        return redirect(url_for('login'))

    email_usuario = request.form['email']
    solicitante = request.form['solicitante']
    prioridade = request.form['prioridade']
    titulo = request.form['titulo']
    localidade = 'Accerth' if session.get('is_admin') else request.form['localidade']
    descricao = request.form['descricao']
    setor = 'TI'
    data_criacao = datetime.now()
    status = 'Pendente'
    anexo = None
    deadline_time = data_criacao + timedelta(hours=PRIORITY_DEADLINES[prioridade])

    # Processar upload de arquivo (apenas um arquivo)
    if 'anexo' in request.files:
        file = request.files['anexo']
        if file and file.filename:
            filename = f"{data_criacao.strftime('%Y%m%d_%H%M%S')}_{file.filename}"
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(file_path)
            anexo = filename

    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()
        # Verificar se a tabela chamados existe
        cursor.execute("SHOW TABLES LIKE 'chamados'")
        if not cursor.fetchone():
            cursor.execute('''
                CREATE TABLE chamados (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    email_usuario VARCHAR(255) NOT NULL,
                    solicitante VARCHAR(255) NOT NULL,
                    prioridade VARCHAR(50) NOT NULL,
                    titulo VARCHAR(255) NOT NULL,
                    localidade VARCHAR(255) NOT NULL,
                    descricao TEXT NOT NULL,
                    setor VARCHAR(50) NOT NULL,
                    data_criacao DATETIME NOT NULL,
                    status VARCHAR(50) DEFAULT 'Pendente',
                    responsavel VARCHAR(255),
                    solucao TEXT,
                    anexo VARCHAR(255),
                    start_time DATETIME,
                    paused BOOLEAN DEFAULT FALSE,
                    total_attendance_time INT DEFAULT 0,
                    deadline_time DATETIME,
                    alert_sent BOOLEAN DEFAULT FALSE,
                    data_conclusao DATETIME
                )
            ''')
            print("✅ Tabela chamados criada em enviar_chamado")

        # Verificar todas as colunas necessárias
        required_columns = [
            ('email_usuario', 'VARCHAR(255) NOT NULL'),
            ('solicitante', 'VARCHAR(255) NOT NULL'),
            ('prioridade', 'VARCHAR(50) NOT NULL'),
            ('titulo', 'VARCHAR(255) NOT NULL'),
            ('localidade', 'VARCHAR(255) NOT NULL'),
            ('descricao', 'TEXT NOT NULL'),
            ('setor', 'VARCHAR(50) NOT NULL'),
            ('data_criacao', 'DATETIME NOT NULL'),
            ('status', 'VARCHAR(50) DEFAULT "Pendente"'),
            ('responsavel', 'VARCHAR(255)'),
            ('solucao', 'TEXT'),
            ('anexo', 'VARCHAR(255)'),
            ('start_time', 'DATETIME'),
            ('paused', 'BOOLEAN DEFAULT FALSE'),
            ('total_attendance_time', 'INT DEFAULT 0'),
            ('deadline_time', 'DATETIME'),
            ('alert_sent', 'BOOLEAN DEFAULT FALSE'),
            ('data_conclusao', 'DATETIME')
        ]
        for column_name, column_def in required_columns:
            cursor.execute(f"SHOW COLUMNS FROM chamados LIKE '{column_name}'")
            if not cursor.fetchone():
                cursor.execute(f"ALTER TABLE chamados ADD COLUMN {column_name} {column_def}")
                print(f"✅ Adicionada coluna {column_name} à tabela chamados")

        cursor.execute('''
            INSERT INTO chamados (email_usuario, solicitante, prioridade, titulo, localidade, descricao, setor, data_criacao, status, anexo, deadline_time)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ''', (email_usuario, solicitante, prioridade, titulo, localidade, descricao, setor, data_criacao, status, anexo, deadline_time))
        conn.commit()
        chamado_id = cursor.lastrowid
        cursor.close()
        conn.close()
        print(f"Chamado {chamado_id} salvo com sucesso, localidade: {localidade}, deadline: {deadline_time}")
    except mysql.connector.Error as e:
        print(f"❌ Erro ao salvar chamado no banco: {e}")
        return render_template('confirmacao.html', titulo=titulo, erro="Erro ao salvar o chamado no banco de dados: " + str(e))

    email_setor = 'suporteti@accerth.com'
    assunto = f"[#{chamado_id}][{prioridade}] {titulo} - TI"
    corpo = f"""
Chamado #{chamado_id}
Enviado por: {email_usuario}
Solicitante: {solicitante}
Setor: TI
Prioridade: {prioridade}
Localidade: {localidade}
Status: {status}
Responsável: Não atribuído
Anexo: {anexo or 'Nenhum'}
Prazo Limite: {deadline_time}

Título: {titulo}

Descrição:
{descricao}
"""
    enviar_email(destinatarios=[email_setor], assunto=assunto, corpo=corpo, reply_to=email_usuario)

    assunto_confirmacao = f"Confirmação: Recebemos seu chamado #{chamado_id}"
    corpo_confirmacao = f"""
Prezado(a) {solicitante},

Recebemos seu chamado com sucesso. Nossa equipe de suporte de TI já está analisando sua solicitação. Abaixo estão os detalhes do seu chamado:

Chamado: #{chamado_id}
Título: {titulo}
Prioridade: {prioridade}
Localidade: {localidade}
Status: {status}
Responsável: Não atribuído
Anexo: {anexo or 'Nenhum'}
Prazo Limite: {deadline_time}
Descrição: {descricao}

Entraremos em contato em breve com atualizações sobre o seu chamado. Caso precise de mais informações, você pode responder a este e-mail.

Atenciosamente,
Equipe de Suporte TI - Accerth
"""
    enviar_email(destinatarios=[email_usuario], assunto=assunto_confirmacao, corpo=corpo_confirmacao)

    return render_template('confirmacao.html', titulo=titulo, chamado_id=chamado_id, lang=session.get('language', 'pt'))

@app.route('/suportetiaccerth/chamados/<unidade>')
def listar_chamados(unidade):
    if 'username' not in session:
        print("Nenhum usuário logado, redirecionando para /login")
        flash('Por favor, faça login para acessar os chamados.', 'error')
        return redirect(url_for('login'))

    check_deadlines()  # Verificar prazos ao carregar a página

    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM chamados WHERE localidade = %s ORDER BY data_criacao DESC', (unidade,))
        chamados = cursor.fetchall()
        now = datetime.now()
        for chamado in chamados:
            chamado['prioridade_normalized'] = normalize_string(chamado['prioridade'])
            chamado['status_normalized'] = normalize_string(chamado['status'] if chamado['status'] else 'Pendente')
            # Calcular tempo restante
            if chamado['deadline_time'] and chamado['status'] != 'Concluído':
                tempo_restante = int((chamado['deadline_time'] - now).total_seconds())
                chamado['tempo_restante'] = max(tempo_restante, 0)
            else:
                chamado['tempo_restante'] = 0
            # Calcular tempo em atendimento
            if chamado['status'] == 'Em Atendimento' and chamado.get('start_time') and not chamado.get('paused', False):
                elapsed = int((now - chamado['start_time']).total_seconds())
            else:
                elapsed = 0
            chamado['elapsed_time'] = chamado.get('total_attendance_time', 0) + elapsed
            # Calcular tempo total do chamado
            if chamado['status'] == 'Concluído' and chamado.get('data_conclusao'):
                total_time = int((chamado['data_conclusao'] - chamado['data_criacao']).total_seconds())
            else:
                total_time = int((now - chamado['data_criacao']).total_seconds())
            chamado['total_attendance_time'] = total_time
        cursor.close()
        conn.close()
    except mysql.connector.Error as e:
        print(f"❌ Erro ao consultar chamados: {e}")
        chamados = []
    return render_template('chamados.html', unidade=unidade, chamados=chamados, is_admin=session.get('is_admin'), now=now, lang=session.get('language', 'pt'))

@app.route('/suportetiaccerth/get_tempo_restante/<int:id>')
def get_tempo_restante(id):
    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT deadline_time, status FROM chamados WHERE id = %s', (id,))
        chamado = cursor.fetchone()
        cursor.close()
        conn.close()
        if not chamado:
            return jsonify({'error': 'Chamado não encontrado.'}), 404
        now = datetime.now()
        if chamado['deadline_time'] and chamado['status'] != 'Concluído':
            tempo_restante = int((chamado['deadline_time'] - now).total_seconds())
            return jsonify({'tempo_restante': max(tempo_restante, 0)})
        return jsonify({'tempo_restante': 0})
    except mysql.connector.Error as e:
        print(f"❌ Erro ao obter tempo restante: {e}")
        return jsonify({'error': 'Erro ao processar tempo restante.'}), 500

@app.route('/suportetiaccerth/get_tempo_total/<int:id>')
def get_tempo_total(id):
    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT data_criacao, data_conclusao, status FROM chamados WHERE id = %s', (id,))
        chamado = cursor.fetchone()
        cursor.close()
        conn.close()
        if not chamado:
            return jsonify({'error': 'Chamado não encontrado.'}), 404
        now = datetime.now()
        if chamado['status'] == 'Concluído' and chamado['data_conclusao']:
            tempo_total = int((chamado['data_conclusao'] - chamado['data_criacao']).total_seconds())
        else:
            tempo_total = int((now - chamado['data_criacao']).total_seconds())
        return jsonify({'tempo_total': max(tempo_total, 0)})
    except mysql.connector.Error as e:
        print(f"❌ Erro ao obter tempo total: {e}")
        return jsonify({'error': 'Erro ao processar tempo total.'}), 500

@app.route('/suportetiaccerth/controlar_cronometro/<int:id>', methods=['POST'])
def controlar_cronometro(id):
    if 'username' not in session or not session.get('is_admin'):
        return jsonify({'error': 'Acesso restrito a administradores.'}), 403

    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM chamados WHERE id = %s', (id,))
        chamado = cursor.fetchone()
        if not chamado:
            cursor.close()
            conn.close()
            return jsonify({'error': 'Chamado não encontrado.'}), 404

        action = request.form.get('action')
        now = datetime.now()

        if action == 'start' and chamado.get('paused', False):
            cursor.execute('UPDATE chamados SET paused = FALSE, start_time = %s WHERE id = %s', (now, id))
        elif action == 'pause' and not chamado.get('paused', False) and chamado.get('start_time'):
            elapsed = int((now - chamado['start_time']).total_seconds())
            total_time = chamado.get('total_attendance_time', 0) + elapsed
            cursor.execute('UPDATE chamados SET paused = TRUE, total_attendance_time = %s, start_time = NULL WHERE id = %s', (total_time, id))

        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({'success': True})
    except mysql.connector.Error as e:
        print(f"❌ Erro ao controlar cronômetro: {e}")
        return jsonify({'error': 'Erro ao processar cronômetro.'}), 500

@app.route('/suportetiaccerth/editar_chamado/<int:id>', methods=['GET', 'POST'])
def editar_chamado(id):
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à edição de chamado")
        flash('Acesso restrito a administradores.', 'error')
        return redirect(url_for('login'))

    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)

        if request.method == 'POST':
            status = request.form['status']
            responsavel = request.form['responsavel']
            solucao = request.form['solucao']
            now = datetime.now()

            cursor.execute('SELECT * FROM chamados WHERE id = %s', (id,))
            chamado = cursor.fetchone()

            # Gerenciar cronômetro e data de conclusão
            if status == 'Em Atendimento' and chamado['status'] != 'Em Atendimento':
                cursor.execute('UPDATE chamados SET start_time = %s, paused = FALSE, alert_sent = FALSE, data_conclusao = NULL WHERE id = %s', (now, id))
            elif status != 'Em Atendimento' and chamado['status'] == 'Em Atendimento' and not chamado.get('paused', False) and chamado.get('start_time'):
                elapsed = int((now - chamado['start_time']).total_seconds())
                total_time = chamado.get('total_attendance_time', 0) + elapsed
                cursor.execute('UPDATE chamados SET total_attendance_time = %s, start_time = NULL, paused = TRUE WHERE id = %s', (total_time, id))
            elif status == 'Concluído' and chamado['status'] != 'Concluído':
                cursor.execute('UPDATE chamados SET data_conclusao = %s WHERE id = %s', (now, id))
                if chamado['status'] == 'Em Atendimento' and not chamado.get('paused', False) and chamado.get('start_time'):
                    elapsed = int((now - chamado['start_time']).total_seconds())
                    total_time = chamado.get('total_attendance_time', 0) + elapsed
                    cursor.execute('UPDATE chamados SET total_attendance_time = %s, start_time = NULL, paused = TRUE WHERE id = %s', (total_time, id))

            cursor.execute('''
                UPDATE chamados
                SET status = %s, responsavel = %s, solucao = %s
                WHERE id = %s
            ''', (status, responsavel, solucao, id))
            conn.commit()

            cursor.execute('SELECT * FROM chamados WHERE id = %s', (id,))
            chamado = cursor.fetchone()
            chamado['prioridade_normalized'] = normalize_string(chamado['prioridade'])
            chamado['status_normalized'] = normalize_string(chamado['status'] if chamado['status'] else 'Pendente')

            email_setor = 'suporteti@accerth.com'
            destinatarios = [email_setor]
            if chamado['email_usuario']:
                destinatarios.append(chamado['email_usuario'])
            if responsavel and responsavel != chamado.get('responsavel', ''):
                destinatarios.append(responsavel)

            assunto = f"[#{chamado['id']}][{chamado['prioridade']}] Atualização do Chamado - {chamado['titulo']}"
            corpo = f"""
Chamado #{chamado['id']} atualizado
Enviado por: {chamado['email_usuario']}
Solicitante: {chamado.get('solicitante', 'Não informado')}
Setor: TI
Prioridade: {chamado['prioridade']}
Localidade: {chamado['localidade']}
Status: {status}
Responsável: {responsavel or 'Não atribuído'}
Solução: {solucao or 'Não especificada'}
Anexo: {chamado.get('anexo', 'Nenhum')}
Prazo Limite: {chamado.get('deadline_time', 'Não definido')}

Título: {chamado['titulo']}

Descrição:
{chamado['descricao']}

Atenciosamente,
Equipe de Suporte TI - Accerth
"""
            enviar_email(destinatarios, assunto, corpo)

            cursor.close()
            conn.close()
            print(f"Chamado {id} atualizado com status: {status}, responsavel: {responsavel}, solucao: {solucao}")
            flash('Chamado atualizado com sucesso!', 'success')
            return redirect(url_for('listar_chamados', unidade=chamado['localidade']))

        cursor.execute('SELECT * FROM chamados WHERE id = %s', (id,))
        chamado = cursor.fetchone()
        if chamado:
            chamado['prioridade_normalized'] = normalize_string(chamado['prioridade'])
            chamado['status_normalized'] = normalize_string(chamado['status'] if chamado['status'] else 'Pendente')
        cursor.close()
        conn.close()

        if not chamado:
            flash('Chamado não encontrado.', 'error')
            return redirect(url_for('listar_chamados', unidade=session.get('unidade', 'Accerth')))

        return render_template('editar_chamado.html', chamado=chamado, lang=session.get('language', 'pt'))
    except mysql.connector.Error as e:
        print(f"❌ Erro ao acessar/editar chamado: {e}")
        flash('Erro ao processar o chamado.', 'error')
        return redirect(url_for('listar_chamados', unidade=session.get('unidade', 'Accerth')))

@app.route('/suportetiaccerth/excluir_chamado/<int:id>', methods=['POST'])
def excluir_chamado(id):
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à exclusão de chamado")
        flash('Acesso restrito a administradores.', 'error')
        return redirect(url_for('login'))

    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)

        cursor.execute('SELECT * FROM chamados WHERE id = %s', (id,))
        chamado = cursor.fetchone()

        if not chamado:
            cursor.close()
            conn.close()
            flash('Chamado não encontrado.', 'error')
            return redirect(url_for('listar_chamados', unidade=session.get('unidade', 'Accerth')))

        chamado['prioridade_normalized'] = normalize_string(chamado['prioridade'])
        chamado['status_normalized'] = normalize_string(chamado['status'] if chamado['status'] else 'Pendente')

        cursor.execute('DELETE FROM chamados WHERE id = %s', (id,))
        conn.commit()

        email_setor = 'suporteti@accerth.com'
        destinatarios = [email_setor]
        if chamado['email_usuario']:
            destinatarios.append(chamado['email_usuario'])
        if chamado.get('responsavel', ''):
            destinatarios.append(chamado['responsavel'])

        assunto = f"[#{chamado['id']}][{chamado['prioridade']}] Chamado Excluído - {chamado['titulo']}"
        corpo = f"""
Chamado #{chamado['id']} foi excluído
Enviado por: {chamado['email_usuario']}
Solicitante: {chamado.get('solicitante', 'Não informado')}
Setor: TI
Prioridade: {chamado['prioridade']}
Localidade: {chamado['localidade']}
Status: {chamado['status']}
Responsável: {chamado.get('responsavel', 'Não atribuído')}
Anexo: {chamado.get('anexo', 'Nenhum')}
Prazo Limite: {chamado.get('deadline_time', 'Não definido')}

Título: {chamado['titulo']}

Descrição:
{chamado['descricao']}

Atenciosamente,
Equipe de Suporte TI - Accerth
"""
        enviar_email(destinatarios, assunto, corpo)

        cursor.close()
        conn.close()
        print(f"Chamado {id} excluído com sucesso")
        flash('Chamado excluído com sucesso!', 'success')
        return redirect(url_for('listar_chamados', unidade=chamado['localidade']))
    except mysql.connector.Error as e:
        print(f"❌ Erro ao excluir chamado: {e}")
        flash('Erro ao excluir o chamado.', 'error')
        return redirect(url_for('listar_chamados', unidade=session.get('unidade', 'Accerth')))

@app.route('/suportetiaccerth/ti')
def ti():
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à página /ti")
        flash('Acesso restrito a administradores.', 'error')
        return redirect(url_for('login'))

    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)

        # Buscar todas as unidades (baseado na coluna 'unidade' da tabela usuarios)
        cursor.execute('SELECT DISTINCT unidade FROM usuarios')
        units = [{'unidade': row['unidade']} for row in cursor.fetchall()]

        # Buscar todos os usuários
        cursor.execute('SELECT username, unidade, is_admin FROM usuarios')
        users = [{'username': row['username'], 'unidade': row['unidade'], 'is_admin': row['is_admin']} for row in cursor.fetchall()]

        cursor.close()
        conn.close()

        print(f"Renderizando ti.html para usuário {session['username']}, unidade: {session['unidade']}")
        return render_template('ti.html', user=session.get('username'), is_admin=session.get('is_admin'), unidade=session.get('unidade'), units=units, users=users, lang=session.get('language', 'pt'))
    except mysql.connector.Error as e:
        print(f"❌ Erro ao carregar dados para /ti: {e}")
        flash('Erro ao carregar dados.', 'error')
        return render_template('ti.html', user=session.get('username'), is_admin=session.get('is_admin'), unidade=session.get('unidade'), units=[], users=[], lang=session.get('language', 'pt'))

@app.route('/suportetiaccerth/inventory')
def inventory():
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à página /inventory")
        flash('Acesso restrito a administradores.', 'error')
        return redirect(url_for('login'))

    print(f"Renderizando inventory.html para usuário {session['username']}, unidade: {session['unidade']}")
    return render_template('inventory.html', user=session.get('username'), lang=session.get('language', 'pt'))

@app.route('/suportetiaccerth/monitores')
def monitores():
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à página /monitores")
        flash('Acesso restrito a administradores.', 'error')
        return redirect(url_for('login'))

    print(f"Renderizando monitores.html para usuário {session['username']}, unidade: {session['unidade']}")
    return render_template('monitores.html', user=session.get('username'), lang=session.get('language', 'pt'))

@app.route('/suportetiaccerth/load_inventory', methods=['POST'])
def load_inventory():
    print("Iniciando carga do inventário")
    try:
        data = request.get_json(force=True)  # force=True para garantir parsing
        print(f"Dados recebidos: {data}")
        if not data or not isinstance(data, list):
            print("Erro: JSON vazio ou inválido")
            return jsonify({'error': 'JSON vazio ou inválido'}), 400

        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()
        inserted_items = 0

        for item in data:
            print(f"Processando item: {item}")
            user = item.get('nome')
            property = item.get('propriedade')
            serial_number = item.get('senha')
            location = item.get('localidade')

            if not all([user, property, serial_number, location]):
                print(f"Erro: Item inválido, campos faltando: {item}")
                continue

            # Inferir status
            if 'User Não Definido' in user or 'Estoque' in user:
                status = 'Estoque'
            elif 'Defeito' in user or 'Apresentando Falha' in user:
                status = 'Falhando'
            else:
                status = 'Funcionando'

            # Inferir type
            type_ = 'Notebook' if 'User Não Definido' in user or 'Estoque' in user else ('Monitor' if len(user) % 2 == 0 else 'Notebook')

            try:
                cursor.execute('''
                    INSERT INTO inventory (user, property, serial_number, location, status, type)
                    VALUES (%s, %s, %s, %s, %s, %s)
                ''', (user, property, serial_number, location, status, type_))
                inserted_items += 1
                print(f"Item inserido: {user}, {property}, {serial_number}, {location}, {status}, {type_}")
            except mysql.connector.Error as e:
                print(f"Erro ao inserir item {item}: {e}")
                continue

        conn.commit()
        print(f"Total de itens inseridos: {inserted_items}")
        cursor.close()
        conn.close()

        if inserted_items == 0:
            print("Aviso: Nenhum item válido foi inserido")
            return jsonify({'error': 'Nenhum item válido foi inserido'}), 400
        return jsonify({'message': f'Inventário carregado com sucesso! {inserted_items} itens inseridos.'})
    except mysql.connector.Error as e:
        print(f"Erro ao conectar ao banco: {e}")
        return jsonify({'error': f'Erro ao carregar inventário: {e}'}), 500
    except Exception as e:
        print(f"Erro inesperado: {e}")
        return jsonify({'error': f'Erro inesperado: {e}'}), 500

@app.route('/suportetiaccerth/inventory/<type>')
def get_inventory(type):
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à /inventory/<type>")
        return jsonify({'error': 'Acesso restrito a administradores.'}), 403

    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM inventory WHERE type = %s', (type.capitalize(),))
        items = cursor.fetchall()
        cursor.close()
        conn.close()
        print(f"Inventário tipo {type} retornado com sucesso")
        return jsonify(items)
    except mysql.connector.Error as e:
        print(f"❌ Erro ao obter inventário: {e}")
        return jsonify({'error': f'Erro ao obter inventário: {e}'}), 500

@app.route('/suportetiaccerth/inventory/update', methods=['POST'])
def update_inventory():
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à /inventory/update")
        return jsonify({'error': 'Acesso restrito a administradores.'}), 403

    try:
        data = request.get_json()
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE inventory
            SET user = %s, property = %s, serial_number = %s, location = %s, status = %s, type = %s
            WHERE id = %s
        ''', (data['user'], data['property'], data['serial_number'], data['location'], data['status'], data['type'], data['id']))
        conn.commit()
        cursor.close()
        conn.close()
        print(f"Item do inventário {data['id']} atualizado com sucesso")
        return jsonify({'message': 'Item atualizado com sucesso!'})
    except mysql.connector.Error as e:
        print(f"❌ Erro ao atualizar inventário: {e}")
        return jsonify({'error': f'Erro ao atualizar inventário: {e}'}), 500

@app.route('/suportetiaccerth/inventory/delete/<int:id>', methods=['DELETE'])
def delete_inventory(id):
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à /inventory/delete")
        return jsonify({'error': 'Acesso restrito a administradores.'}), 403

    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM inventory WHERE id = %s', (id,))
        conn.commit()
        cursor.close()
        conn.close()
        print(f"Item do inventário {id} excluído com sucesso")
        return jsonify({'message': 'Item excluído com sucesso!'})
    except mysql.connector.Error as e:
        print(f"❌ Erro ao excluir item do inventário: {e}")
        return jsonify({'error': f'Erro ao excluir item: {e}'}), 500

@app.route('/suportetiaccerth/register_unit', methods=['POST'])
def register_unit():
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à /register_unit")
        flash('Acesso restrito a administradores.', 'error')
        return redirect(url_for('login'))

    unit_name = request.form.get('unit_name')
    unit_password = request.form.get('unit_password')

    if not unit_name or not unit_password:
        flash('Nome da unidade e senha são obrigatórios.', 'error')
        return redirect(url_for('ti'))

    # Gerar hash da senha
    hashed_password = bcrypt.hashpw(unit_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()

        # Inserir nova unidade como usuário (username=unit_name, unidade=unit_name, is_admin=False)
        cursor.execute('''
            INSERT INTO usuarios (username, senha, unidade, is_admin)
            VALUES (%s, %s, %s, %s)
        ''', (unit_name, hashed_password, unit_name, False))
        conn.commit()

        cursor.close()
        conn.close()

        print(f"Unidade {unit_name} cadastrada com sucesso")
        flash('Unidade cadastrada com sucesso!', 'success')
        return redirect(url_for('ti'))
    except mysql.connector.Error as e:
        print(f"❌ Erro ao cadastrar unidade: {e}")
        flash(f'Erro ao cadastrar unidade: {e}', 'error')
        return redirect(url_for('ti'))

@app.route('/suportetiaccerth/register_user', methods=['POST'])
def register_user():
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à /register_user")
        flash('Acesso restrito a administradores.', 'error')
        return redirect(url_for('login'))

    user_name = request.form.get('user_name')
    user_password = request.form.get('user_password')
    is_admin = request.form.get('is_admin', 'off') == 'on'  # Campo checkbox para is_admin

    if not user_name or not user_password:
        flash('Nome do usuário e senha são obrigatórios.', 'error')
        return redirect(url_for('ti'))

    # Gerar hash da senha
    hashed_password = bcrypt.hashpw(user_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()

        # Inserir novo usuário (unidade padrão 'Accerth' para usuários admin, ou permitir escolha se necessário)
        cursor.execute('''
            INSERT INTO usuarios (username, senha, unidade, is_admin)
            VALUES (%s, %s, %s, %s)
        ''', (user_name, hashed_password, 'Accerth', is_admin))
        conn.commit()

        cursor.close()
        conn.close()

        print(f"Usuário {user_name} cadastrado com sucesso, is_admin: {is_admin}")
        flash('Usuário cadastrado com sucesso!', 'success')
        return redirect(url_for('ti'))
    except mysql.connector.Error as e:
        print(f"❌ Erro ao cadastrar usuário: {e}")
        flash(f'Erro ao cadastrar usuário: {e}', 'error')
        return redirect(url_for('ti'))

@app.route('/suportetiaccerth/units', methods=['GET'])
def get_units():
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à /units")
        return jsonify({'error': 'Acesso restrito a administradores.'}), 403
    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT id, unidade FROM usuarios WHERE is_admin = FALSE')
        units = cursor.fetchall()
        cursor.close()
        conn.close()
        print(f"Retornando {len(units)} unidades para usuário {session['username']}")
        return jsonify(units)
    except mysql.connector.Error as e:
        print(f"❌ Erro ao obter unidades: {e}")
        return jsonify({'error': f'Erro ao obter unidades: {e}'}), 500

@app.route('/suportetiaccerth/unit/update', methods=['POST'])
def update_unit():
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à /unit/update")
        return jsonify({'error': 'Acesso restrito a administradores.'}), 403
    try:
        data = request.get_json()
        unit_id = data.get('id')
        unit_name = data.get('unit_name')
        unit_password = data.get('unit_password')

        if not unit_id or not unit_name:
            return jsonify({'error': 'ID e nome da unidade são obrigatórios.'}), 400

        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()

        if unit_password:
            hashed_password = bcrypt.hashpw(unit_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            cursor.execute('''
                UPDATE usuarios
                SET username = %s, unidade = %s, senha = %s
                WHERE id = %s AND is_admin = FALSE
            ''', (unit_name, unit_name, hashed_password, unit_id))
        else:
            cursor.execute('''
                UPDATE usuarios
                SET username = %s, unidade = %s
                WHERE id = %s AND is_admin = FALSE
            ''', (unit_name, unit_name, unit_id))

        if cursor.rowcount == 0:
            cursor.close()
            conn.close()
            return jsonify({'error': 'Unidade não encontrada ou não é uma unidade válida.'}), 404

        conn.commit()
        cursor.close()
        conn.close()
        print(f"Unidade {unit_id} atualizada com sucesso para {unit_name}")
        return jsonify({'message': 'Unidade atualizada com sucesso!'})
    except mysql.connector.Error as e:
        print(f"❌ Erro ao atualizar unidade: {e}")
        return jsonify({'error': f'Erro ao atualizar unidade: {e}'}), 500

@app.route('/suportetiaccerth/unit/delete/<int:id>', methods=['DELETE'])
def delete_unit(id):
    if 'username' not in session or not session.get('is_admin'):
        print("Tentativa de acesso não autorizado à /unit/delete")
        return jsonify({'error': 'Acesso restrito a administradores.'}), 403
    try:
        conn = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM usuarios WHERE id = %s AND is_admin = FALSE', (id,))
        if cursor.rowcount == 0:
            cursor.close()
            conn.close()
            return jsonify({'error': 'Unidade não encontrada ou não é uma unidade válida.'}), 404
        conn.commit()
        cursor.close()
        conn.close()
        print(f"Unidade {id} excluída com sucesso")
        return jsonify({'message': 'Unidade excluída com sucesso!'})
    except mysql.connector.Error as e:
        print(f"❌ Erro ao excluir unidade: {e}")
        return jsonify({'error': f'Erro ao excluir unidade: {e}'}), 500

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)