# Servidor do chat em grupo
# Cada cliente que conecta ganha uma thread. Quando alguem manda mensagem,
# o servidor repassa pra todos. Se alguem for marcado com @ e estiver
# offline, o servidor manda um email de aviso.

import socket
import threading
import json
from smtp_cliente import enviar_email

with open("config.json", encoding="utf-8") as f:
    config = json.load(f)

HOST = config["chat"]["host"]
PORTA = config["chat"]["porta"]

clientes = {}  # nome -> socket do cliente
emails = {}  # nome -> email, inclusive para usuarios offline
trava = threading.Lock()  # pra duas threads nao mexerem no dicionario ao mesmo tempo


def mandar(sock, texto):
    try:
        sock.send((texto + "\n").encode("utf-8"))
    except:
        pass


def mandar_para_todos(texto):
    with trava:
        lista = list(clientes.values())
    for sock in lista:
        mandar(sock, texto)


def avisar_por_email(nome, destino, autor, texto):
    assunto = "Chat Redes - " + autor + " te mencionou"
    corpo = "Oi " + nome + "!\n\n"
    corpo += autor + " te mencionou no chat enquanto voce estava offline:\n\n"
    corpo += '"' + texto + '"\n'
    try:
        print("Mandando email para", destino)
        enviar_email(config["smtp"], destino, assunto, corpo)
        mandar_para_todos("INFO " + nome + " esta offline e foi avisado por email")
    except Exception as e:
        print("Erro ao mandar email:", e)


def ver_mencoes(autor, texto):
    for palavra in texto.split():
        if palavra.startswith("@"):
            nome = palavra[1:].strip(".,!?").lower()
            with trava:
                if nome == autor or nome in clientes:
                    continue
                destino = emails.get(nome)
            if destino:
                threading.Thread(
                    target=avisar_por_email, args=(nome, destino, autor, texto)
                ).start()


def cadastrar_cliente(conn, arq):
    for linha in arq:
        campos = linha.split()
        if len(campos) != 3 or campos[0] != "NICK":
            mandar(conn, "ERRO informe o apelido e o e-mail no formato NICK apelido email")
            continue

        nome, email = campos[1].lower(), campos[2]
        if nome != nome.strip(".,!?"):
            mandar(conn, "ERRO o apelido não pode começar ou terminar com . , ! ou ?")
            continue

        boas_vindas = "OK bem-vindo, " + nome + "! Digite /ajuda para ver os comandos\n"
        with trava:
            if nome not in clientes:
                # Confirma o cadastro antes de o socket receber broadcasts.
                conn.sendall(boas_vindas.encode("utf-8"))
                clientes[nome] = conn
                emails[nome] = email
                return nome
        mandar(conn, "ERRO esse nome ja esta em uso")

    return None


def atender_cliente(conn, endereco):
    nome = None
    try:
        with conn, conn.makefile("r", encoding="utf-8") as arq:
            nome = cadastrar_cliente(conn, arq)
            if nome is None:
                return

            print(nome, "entrou", endereco)
            mandar_para_todos("INFO " + nome + " entrou no chat")

            for linha in arq:
                texto = linha.strip()
                if texto == "":
                    continue

                if texto == "/sair":
                    break
                elif texto == "/online":
                    with trava:
                        online = ", ".join(clientes)
                    mandar(conn, "INFO online: " + online)
                elif texto == "/email" or texto.startswith("/email "):
                    email = texto[7:].strip()
                    if len(email.split()) != 1:
                        mandar(conn, "ERRO informe um e-mail sem espaços")
                        continue
                    with trava:
                        emails[nome] = email
                    mandar(conn, "OK email cadastrado: " + email)
                elif texto == "/ajuda":
                    mandar(conn, "INFO comandos: /online, /email seu@email.com, /sair. Use @nome pra marcar alguem")
                else:
                    print(nome + ":", texto)
                    mandar_para_todos("MSG " + nome + ": " + texto)
                    ver_mencoes(nome, texto)
    except (OSError, UnicodeError):
        pass  # cliente caiu
    finally:
        if nome is not None:
            with trava:
                del clientes[nome]
            print(nome, "saiu")
            mandar_para_todos("INFO " + nome + " saiu do chat")


servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
servidor.bind((HOST, PORTA))
servidor.listen()
print("Servidor rodando na porta", PORTA)

while True:
    conn, endereco = servidor.accept()
    t = threading.Thread(target=atender_cliente, args=(conn, endereco))
    t.daemon = True
    t.start()
