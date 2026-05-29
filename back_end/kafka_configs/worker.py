from kafka_configs.tasks.enviar_email import enviar_email
from kafka_configs.tasks.enviar_email_para_excluir_conta import enviar_email_para_excluir_conta
from kafka_configs.consumer import consumers

# Dicionario com as funcoes que serao executadas na fila
PROCESSOS = {
    'enviar_email': enviar_email,
    'enviar_email_para_excluir_conta': enviar_email_para_excluir_conta
}

for message in consumers: 
    try:
        topic = message.topic
        value = message.value
        funcao = PROCESSOS.get(topic)
        if funcao is None:
            print(f'Tópico "{topic}" não tem handler registrado')
            continue
        funcao(value)
    except Exception as e:
        print(f'Erro ao processar mensagem: {e}')