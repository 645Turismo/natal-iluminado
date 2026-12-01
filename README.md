# Natal Iluminado · controle de saídas

Página para a equipe (em qualquer dispositivo) lançar saídas e retornos dos ônibus do Natal Iluminado 2026, por local de saída (Interlagos, Parada Inglesa e Vila Matilde). Tudo vai para a planilha **CONTROLE SAIDA – Natal Iluminado**, uma aba por origem e dia (`28/11` para Interlagos, `PI 28/11`, `VM 28/11`).

- `index.html`: a página inteira (sem build). Publicada pelo GitHub Pages.
- `backend/Code.gs`: o servidor (Google Apps Script ligado à planilha). Como implantar: [`backend/IMPLANTAR.md`](backend/IMPLANTAR.md).
- `testes/teste_pagina.py`: testa a página com tudo simulado. `py testes/teste_pagina.py`.

A página funciona de dois jeitos:
- **Site** (GitHub Pages / domínio próprio): conversa com o backend Apps Script e pede um código de acesso.
- **Dentro do Claude** (artefato): usa o conector Google Sheets de quem abre.
