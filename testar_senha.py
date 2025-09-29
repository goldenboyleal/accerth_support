import bcrypt

hash_stored = "$2b$12$NjDPWCTNDruDyzD.VN47RuSNpQMiALlcDCxzXSR8YYMWE4K.Cpldu".encode('utf-8')
senhas_teste = ["Admin123", "admin123"]

for senha in senhas_teste:
    senha_encoded = senha.encode('utf-8')
    print(f"Testando senha '{senha}': {bcrypt.checkpw(senha_encoded, hash_stored)}")