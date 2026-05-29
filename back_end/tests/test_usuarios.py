from main import app
from fastapi.testclient import TestClient
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
client = TestClient(app)

dict_info = {
    'usuario_nome': 'dawdad',
    'usuario_email': 'user@example.com',
    'usuario_senha': 'cauan123',
    'confirmar_senha': 'cauan123'
}


def test_usuario():
    # Corrigido: adicionado o prefixo '/user' antes de '/cadastro'
    resposta = client.post('/user/cadastro', json=dict_info)
    
    assert resposta.status_code == 200
    assert resposta.json() == {'message': 'Usuário cadastrado com sucesso!'}