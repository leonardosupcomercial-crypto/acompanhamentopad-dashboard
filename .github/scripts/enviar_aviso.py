#!/usr/bin/env python3
"""Envia o aviso de atualização do painel PAD por e-mail.

Usa só a biblioteca padrão do Python. Os dados sensíveis (servidor, login, senha e
lista de destinatários) vêm de "Secrets" do GitHub e nunca são impressos no log,
porque o repositório é público e o log também.

Os destinatários vão em cópia oculta (CCO): quem recebe não vê os e-mails dos outros.
O e-mail não leva nenhum número do painel, só o aviso, a data e o link.
"""
import json
import os
import re
import smtplib
import ssl
import sys
from email.message import EmailMessage
from email.utils import formataddr


def ler_destinatarios(texto):
    """Aceita endereços separados por vírgula, ponto e vírgula ou quebra de linha."""
    vistos, lista = set(), []
    for parte in re.split(r"[,;\n]+", texto or ""):
        parte = parte.strip()
        if not parte:
            continue
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", parte):
            # não imprime o endereço: o log do GitHub é público
            raise ValueError("Há um endereço inválido na lista de destinatários (segredo EMAIL_DESTINATARIOS).")
        chave = parte.lower()
        if chave not in vistos:
            vistos.add(chave)
            lista.append(parte)
    if not lista:
        raise ValueError("A lista de destinatários está vazia (segredo EMAIL_DESTINATARIOS).")
    return lista


def formatar_data(iso):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", iso or ""):
        raise ValueError("Data em formato inesperado (esperado AAAA-MM-DD).")
    ano, mes, dia = iso.split("-")
    return f"{dia}/{mes}/{ano}"


def montar_mensagem(remetente, data_iso, url):
    data_br = formatar_data(data_iso)
    msg = EmailMessage()
    msg["Subject"] = f"Painel PAD atualizado - dados de {data_br}"
    msg["From"] = formataddr(("Painel PAD", remetente))
    msg["To"] = formataddr(("Painel PAD", remetente))  # os destinatários reais vão em CCO
    msg.set_content(
        "Olá,\n\n"
        f"O painel de acompanhamento PAD foi atualizado com os dados de {data_br}.\n\n"
        f"Acesse: {url}\n\n"
        "Esta é uma mensagem automática. Não é necessário responder."
    )
    msg.add_alternative(
        "<html><body style=\"font-family:Arial,Helvetica,sans-serif;color:#1a1c26;\">"
        "<p>Olá,</p>"
        f"<p>O painel de acompanhamento <strong>PAD</strong> foi atualizado com os dados de <strong>{data_br}</strong>.</p>"
        f"<p><a href=\"{url}\" style=\"display:inline-block;background:#273577;color:#ffffff;"
        "padding:10px 18px;border-radius:6px;text-decoration:none;font-weight:bold;\">Abrir o painel</a></p>"
        f"<p style=\"font-size:12px;color:#5b5f74;\">Ou copie o link: {url}<br>"
        "Esta é uma mensagem automática. Não é necessário responder.</p>"
        "</body></html>",
        subtype="html",
    )
    return msg


def enviar(msg, remetente, destinos, servidor, porta, usuario, senha):
    contexto = ssl.create_default_context()
    para = [remetente] + [d for d in destinos if d.lower() != remetente.lower()]
    if porta == 465:
        with smtplib.SMTP_SSL(servidor, porta, context=contexto, timeout=60) as s:
            s.login(usuario, senha)
            s.send_message(msg, from_addr=remetente, to_addrs=para)
    else:  # 587 (ou outra): conexão com STARTTLS obrigatório
        with smtplib.SMTP(servidor, porta, timeout=60) as s:
            s.ehlo()
            s.starttls(context=contexto)
            s.ehlo()
            s.login(usuario, senha)
            s.send_message(msg, from_addr=remetente, to_addrs=para)
    return len(para)


def validar_indice(caminho="dados/indice.json"):
    """Confere o indice.json e devolve a data mais recente (AAAA-MM-DD).

    Falha com mensagem clara se houver erro, para o aviso NÃO sair com o painel quebrado.
    """
    try:
        with open(caminho, encoding="utf-8") as f:
            dados = json.load(f)
    except FileNotFoundError:
        raise ValueError(f"Não encontrei {caminho}.")
    except json.JSONDecodeError as e:
        raise ValueError(f"O {caminho} está com erro de formato (linha {e.lineno}): confira vírgulas e chaves.")

    itens = dados.get("arquivos") if isinstance(dados, dict) else None
    if not isinstance(itens, list) or not itens:
        raise ValueError('O índice precisa ter a lista "arquivos" com pelo menos um item.')

    problemas, datas = [], []
    for i, item in enumerate(itens, start=1):
        data = item.get("data") if isinstance(item, dict) else None
        arq = item.get("arquivo") if isinstance(item, dict) else None
        if not isinstance(data, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", data):
            problemas.append(f"item {i}: campo \"data\" ausente ou fora do formato AAAA-MM-DD")
            continue
        if not isinstance(arq, str) or not arq:
            problemas.append(f"item {i}: campo \"arquivo\" ausente")
            continue
        datas.append(data)
        if not os.path.isfile(arq):
            problemas.append(f"item {i}: o arquivo {arq} não existe no repositório")
        achada = re.search(r"\d{4}-\d{2}-\d{2}", os.path.basename(arq))
        if achada and achada.group(0) != data:
            problemas.append(f"item {i}: a data {data} não bate com o nome do arquivo {arq}")
    if problemas:
        raise ValueError("indice.json com problema(s): " + "; ".join(problemas[:5]))
    return max(datas)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--data":
        # usado pelo workflow: valida o índice e imprime "data=AAAA-MM-DD"
        try:
            print("data=" + validar_indice())
        except ValueError as e:
            print(str(e), file=sys.stderr)
            return 1
        return 0
    env = os.environ
    obrigatorias = ["SMTP_SERVIDOR", "SMTP_USUARIO", "SMTP_SENHA", "EMAIL_DESTINATARIOS", "DATA_ISO", "URL_PAINEL"]
    faltando = [n for n in obrigatorias if not (env.get(n) or "").strip()]
    if faltando:
        print("Faltam segredos/variáveis: " + ", ".join(faltando))
        return 1
    try:
        porta = int((env.get("SMTP_PORTA") or "465").strip())
        destinos = ler_destinatarios(env["EMAIL_DESTINATARIOS"])
        usuario = env["SMTP_USUARIO"].strip()
        remetente = (env.get("EMAIL_REMETENTE") or usuario).strip()
        msg = montar_mensagem(remetente, env["DATA_ISO"].strip(), env["URL_PAINEL"].strip())
        total = enviar(msg, remetente, destinos, env["SMTP_SERVIDOR"].strip(), porta, usuario, env["SMTP_SENHA"])
    except ValueError as e:
        print("Configuração inválida: " + str(e))
        return 1
    except smtplib.SMTPAuthenticationError:
        print("O servidor de e-mail recusou o login. Confira SMTP_USUARIO e SMTP_SENHA (senha de app).")
        return 1
    except smtplib.SMTPResponseException as e:
        print(f"O servidor de e-mail recusou o envio (código {e.smtp_code}).")
        return 1
    except (smtplib.SMTPException, OSError) as e:
        print("Falha ao enviar o e-mail: " + type(e).__name__)
        return 1
    print(f"E-mail enviado ({total} endereço(s) no total, contando o remetente).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
