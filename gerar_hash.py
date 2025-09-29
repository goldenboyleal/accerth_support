import bcrypt
senha = "Admin123".encode('utf-8')
hashed = bcrypt.hashpw(senha, bcrypt.gensalt()).decode('utf-8')
print(hashed)