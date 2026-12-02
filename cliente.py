# Cliente do chat
# uma thread fica recebendo as mensagens e o programa principal le o teclado
# como usar: python cliente.py [ip] [porta]

import argparse
import socket
import threading


def receber(arq):
    for linha in arq:
        linha = linha.strip()
        if linha.startswith("MSG "):
            print(linha[4:])
        elif linha.startswith("INFO ") or linha.startswith("OK "):
            print("  *", linha.split(" ", 1)[1])
        elif linha.startswith("ERRO "):
            print("  ERRO:", linha[5:])
        else:
            print(linha)
    print("Conexao encerrada")


def pedir_campo(rotulo):
    while True:
        valor = input(rotulo).strip()
        if len(valor.split()) == 1:
            return valor
        print("Preencha este campo sem espaços.")


def cadastrar(sock, arq):
    nome = pedir_campo("Nome/apelido (uma palavra): ")
    email = pedir_campo("E-mail para notificações: ")

    while True:
        sock.sendall(f"NICK {nome} {email}\n".encode("utf-8"))
        resposta = arq.readline().strip()
        if resposta.startswith("OK "):
            print("  *", resposta[3:])
            return True
        if not resposta.startswith("ERRO "):
            print("Conexão encerrada antes de confirmar o cadastro.")
            return False

        print("  ERRO:", resposta[5:])
        nome = pedir_campo("Outro apelido: ")


def conversar(ip, porta):
    with socket.create_connection((ip, porta)) as sock, sock.makefile("r", encoding="utf-8") as arq:
        if not cadastrar(sock, arq):
            return

        receptor = threading.Thread(target=receber, args=(arq,), daemon=True)
        receptor.start()
        try:
            while True:
                msg = input()
                sock.sendall((msg + "\n").encode("utf-8"))
                if msg.strip() == "/sair":
                    break
        finally:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass  # a conexão já foi encerrada
            receptor.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Cliente do chat")
    parser.add_argument("ip", nargs="?", default="127.0.0.1")
    parser.add_argument("porta", nargs="?", type=int, default=5000)
    args = parser.parse_args()

    try:
        conversar(args.ip, args.porta)
    except (EOFError, KeyboardInterrupt):
        pass
    except OSError as erro:
        print("Erro de conexão:", erro)
