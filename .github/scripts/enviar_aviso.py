#!/usr/bin/env python3
"""Envia o aviso de atualização do painel PAD por e-mail.

Usa só a biblioteca padrão do Python. Os dados sensíveis (servidor, login, senha e
lista de destinatários) vêm de "Secrets" do GitHub e nunca são impressos no log,
porque o repositório é público e o log também.

Os destinatários vão em cópia oculta (CCO): quem recebe não vê os e-mails dos outros.
O e-mail não leva nenhum número do painel, só o aviso, a data e o link.
"""
import html as htmlmod
import json
import os
import re
import smtplib
import ssl
import sys
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path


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


MESES_PT = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
            "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]

# Logo opcional: se o arquivo logo.png estiver na mesma pasta deste script, vai no cabeçalho.
LOGO_PADRAO = Path(__file__).with_name("logo.png")

# Cores do painel
AZUL, AZUL_ESCURO, VERMELHO = "#273577", "#141b45", "#e0071a"
FUNDO, FUNDO_CARD, LINHA = "#f6f7fb", "#f3f4fb", "#e3e5ef"
TEXTO, TEXTO_SUAVE = "#1a1c26", "#5b5f74"
FONTE = "'Segoe UI',Roboto,Arial,Helvetica,sans-serif"


def mes_ano(iso):
    ano, mes, _ = iso.split("-")
    return f"{MESES_PT[int(mes) - 1]} {ano}"


def montar_html(data_br, mes_ano_txt, url, cid_logo):
    u = htmlmod.escape(url, quote=True)
    if cid_logo:
        logo = (
            f'<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>'
            f'<td bgcolor="#ffffff" style="background:#ffffff;border-radius:8px;padding:8px 14px;">'
            f'<img src="cid:{cid_logo}" alt="KarneKeijo" height="38" '
            f'style="display:block;height:38px;width:auto;border:0;"></td></tr></table>'
        )
    else:
        logo = ""
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>Painel PAD atualizado</title></head>
<body style="margin:0;padding:0;background:{FUNDO};">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:{FUNDO};font-size:1px;">Os dados de {data_br} já estão no painel PAD.</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{FUNDO};">
<tr><td align="center" style="padding:28px 12px;">
  <table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;background:#ffffff;border:1px solid {LINHA};border-radius:14px;overflow:hidden;">
    <tr><td bgcolor="{AZUL}" style="background:{AZUL};background-image:linear-gradient(135deg,{AZUL_ESCURO} 0%,{AZUL} 100%);padding:26px 28px;font-family:{FONTE};">
      {logo}
      <div style="font-size:11px;letter-spacing:2px;color:#ff3344;font-weight:700;text-transform:uppercase;margin-top:20px;">Dashboard de acompanhamento</div>
      <div style="font-size:24px;line-height:1.25;color:#ffffff;font-weight:700;margin-top:6px;">Painel de Acompanhamento &middot; PAD <span style="color:#ffd7db;white-space:nowrap;">/ {mes_ano_txt}</span></div>
    </td></tr>
    <tr><td height="4" bgcolor="{VERMELHO}" style="background:{VERMELHO};font-size:0;line-height:0;height:4px;">&nbsp;</td></tr>
    <tr><td style="padding:30px 28px 6px 28px;font-family:{FONTE};color:{TEXTO};">
      <p style="margin:0 0 8px 0;font-size:18px;font-weight:700;color:{AZUL_ESCURO};">Olá,</p>
      <p style="margin:0;font-size:15px;line-height:1.6;color:{TEXTO};">O painel de acompanhamento <strong>PAD</strong> foi atualizado. Já dá para consultar os números de <strong>Lojas</strong> e <strong>Distribuição</strong>.</p>
    </td></tr>
    <tr><td align="left" style="padding:24px 28px 30px 28px;font-family:{FONTE};">
      <table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
        <td bgcolor="{AZUL}" style="background:{AZUL};border-radius:100px;">
          <a href="{u}" style="display:inline-block;padding:14px 32px;font-family:{FONTE};font-size:15px;font-weight:700;color:#ffffff;text-decoration:none;">Abrir o painel &rarr;</a>
        </td>
      </tr></table>
      <p style="margin:16px 0 0 0;font-size:12px;line-height:1.5;color:{TEXTO_SUAVE};">Se o botão não abrir, copie este link no navegador:<br><a href="{u}" style="color:{AZUL};">{u}</a></p>
    </td></tr>
    <tr><td bgcolor="{FUNDO_CARD}" style="background:{FUNDO_CARD};padding:16px 28px;border-top:1px solid {LINHA};font-family:{FONTE};font-size:12px;line-height:1.5;color:{TEXTO_SUAVE};">
      Mensagem automática &middot; não é necessário responder.
    </td></tr>
  </table>
</td></tr>
</table>
</body></html>"""


def montar_mensagem(remetente, data_iso, url, logo_path=LOGO_PADRAO):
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
    logo_bytes = None
    try:
        if logo_path and Path(logo_path).is_file():
            logo_bytes = Path(logo_path).read_bytes()
    except OSError:
        logo_bytes = None  # sem a logo o e-mail sai igual, só sem a imagem
    cid = make_msgid(domain="painel-pad.local")[1:-1] if logo_bytes else None
    msg.add_alternative(montar_html(data_br, mes_ano(data_iso), url, cid), subtype="html")
    if logo_bytes:
        msg.get_payload()[1].add_related(logo_bytes, maintype="image", subtype="png", cid=f"<{cid}>")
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
