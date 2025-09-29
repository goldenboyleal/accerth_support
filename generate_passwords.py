import bcrypt

def generate_hashed_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

# Senha para o Admin
admin_password = 'Admin123'  # Substitua pela senha desejada
print('Admin:', generate_hashed_password(admin_password))

# Senha padrão para as unidades
unit_password = 'Unidade123'  # Substitua pela senha desejada
unidades = [
    'Accerth', 'EDIMAN -AM', 'GIRP', 'PEA - Manaus', 'REDUC',
    'UTE Canoas', 'UTE Cubatão', 'UTE Edisen', 'UTE Ibirité',
    'UTE Juiz de Fora', 'UTE Macaé', 'UTE Nova Piratininga',
    'UTE Seropédica', 'UTE Termobahia', 'UTE Termoceará',
    'UTE Termorio', 'UTE Três Lagoas', 'UTE Vale do Açú'
]
for unidade in unidades:
    username = unidade.lower().replace(' ', '_').replace('-', '_')
    print(f'{username}:', generate_hashed_password(unit_password))