# Como colocar o backend no ar (uma vez só, ~5 minutos)

O backend é um Google Apps Script ligado à planilha **CONTROLE SAIDA – Natal Iluminado**. Ele roda com a sua conta Google, então a equipe não precisa ter acesso à planilha: só o código de acesso (PIN).

1. Abra https://script.google.com na conta dona da planilha e crie um projeto (ou use Extensões > Apps Script na planilha).
2. O código abre a planilha pelo ID (PLANILHA_ID), então funciona como projeto separado.
3. Apague o que estiver em `Código.gs` e cole todo o conteúdo de [`Code.gs`](Code.gs).
4. Na engrenagem **Configurações do projeto**, em **Propriedades do script**, adicione:
   - Propriedade `PIN`, valor: o código que a equipe vai digitar (ex.: 6 dígitos). Não use uma senha sua.
5. Clique em **Implantar > Nova implantação**.
   - Tipo: **App da Web**
   - Executar como: **Eu**
   - Quem pode acessar: **Qualquer pessoa**
6. Autorize o acesso à planilha quando o Google pedir.
7. Copie a **URL do app da Web** (termina em `/exec`) e mande para o Claude. Ele coloca na página em `API_URL` e publica.

Para testar se está no ar, abra a URL `/exec` no navegador: deve aparecer `{"ok":true,"servico":"natal-iluminado",...}`.

## Depois de mudar o Code.gs

Cole o código novo e use **Implantar > Gerenciar implantações > editar (lápis) > Versão: Nova versão**. Assim a URL continua a mesma.

## Trocar o PIN

Mude a propriedade `PIN` em Configurações do projeto. Vale na hora; cada celular vai pedir o código novo no próximo envio.
