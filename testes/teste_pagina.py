"""Testa a página nos dois modos, com tudo simulado (não toca na planilha real).

1. Dentro do Claude: conector Google Sheets e banco do artefato simulados.
2. Fora do Claude (GitHub Pages): backend Apps Script simulado em memória.

Salva captura.png (modo Claude) e captura_api.png (modo servidor, celular).
Rode: py testes/teste_pagina.py
"""
import asyncio, json, pathlib, sys
from playwright.async_api import async_playwright

PAGE = pathlib.Path(__file__).resolve().parent.parent.joinpath("index.html").as_uri()
rows = [[str(i+1), "6860"+str(i % 10), "N", "Mot", "Guia "+str(i), "10", "-", "-", "18:00",
         "20:00" if i < 3 else "", "5" if i < 3 else ""] for i in range(6)]
falhas = []
def confere(cond, msg):
    print(("ok   " if cond else "FALHA ") + msg)
    if not cond: falhas.append(msg)

MOCK_CLAUDE = """
window.__ranges=[];window.__writes=[];
window.claude={use:async n=>{
 if(n==='mcp')return{callTool:async(s,t,i)=>{if(t==='get_values'){window.__ranges.push(i.range);return{payload:{range:i.range,values:i.range.startsWith("'PI ")?Array.from({length:45},(_, k)=>[String(k+1)]):%s}}}window.__writes.push(i);return{payload:{}}}};
 if(n==='db'){const store={};return{doc:p=>({set:async d=>{store[p]=d},onSnapshot:(n,e)=>{setTimeout(()=>n({exists:false,metadata:{hasPendingWrites:false}}),50);return()=>{}}})}}
 return null}};
""" % json.dumps(rows)

async def modo_claude(b):
    pg = await b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: falhas.append("erro JS: %s" % e))
    await pg.add_init_script(MOCK_CLAUDE)
    await pg.route("**/fonts.googleapis.com/**", lambda r: r.abort())
    await pg.goto(PAGE); await pg.wait_for_timeout(800)
    confere(await pg.text_content("h1") == "Natal Iluminado", "título é só 'Natal Iluminado'")
    abas = await pg.eval_on_selector_all("#origs button", "b=>b.map(x=>x.textContent)")
    confere(abas == ["Interlagos", "Parada Inglesa", "Vila Matilde", "Resumo"], "abas de origem: %s" % abas)
    confere(await pg.text_content("#fBus") == "6", "Interlagos lê a aba sem prefixo (6 ônibus)")
    await pg.click("#origs button[data-o=PI]"); await pg.wait_for_timeout(400)
    r = await pg.evaluate("window.__ranges.at(-1)")
    confere(r.startswith("'PI "), "Parada Inglesa lê a aba %s" % r)
    confere(await pg.text_content("#fBus") == "0", "Parada Inglesa começa vazia")
    # lança uma saída em PI
    await pg.fill("[data-k=pref]", "12345"); await pg.fill("[data-k=mot]", "Zé"); await pg.fill("[data-k=guia]", "Ana")
    await pg.click("#bSaida"); await pg.wait_for_timeout(500)
    w = await pg.evaluate("window.__writes.at(-1)")
    confere(w and w["range"].startswith("'PI ") and w["range"].endswith("!B4:L4"), "saída gravada em %s" % (w and w["range"]))
    await pg.click("#origs button[data-o=INT]"); await pg.wait_for_timeout(400)
    await pg.click("#mRet"); await pg.wait_for_timeout(300)
    await pg.screenshot(path="captura.png")
    await pg.close()

async def modo_api(b):
    srv = {"PI 05/12": [], "rasc": {}, "pedidos": 0}
    async def api(route):
        req = json.loads(route.request.post_data)
        srv["pedidos"] += 1
        if req.get("pin") != "Senha_Teste1":
            return await route.fulfill(json={"ok": False, "codigo": "pin", "erro": "Senha incorreta."})
        if req["acao"] == "entrar":
            return await route.fulfill(json={"ok": True})
        if req["acao"] == "resumo":
            abas = {}
            for k, p in {"INT": "", "PI": "PI ", "VM": "VM "}.items():
                for d in ["28/11","29/11","05/12","06/12","12/12","13/12","19/12","20/12"]:
                    abas[k + "|" + d] = srv.get(p + d, [])
            return await route.fulfill(json={"ok": True, "abas": abas})
        aba = {"INT": "", "PI": "PI ", "VM": "VM "}[req["origem"]] + req["dia"]
        linhas = srv.setdefault(aba, [])
        a = req["acao"]
        if a == "ler": out = {"ok": True, "linhas": linhas}
        elif a == "saida":
            feitas = []
            for x in req["saidas"]:
                linhas.append([str(len(linhas)+1), x["pref"], x["art"], x["mot"], x["guia"], x["pax"], x["pe"], x["pcd"], x["hora"], "", "", x["obs"]])
                feitas.append({"id": x["id"], "n": str(len(linhas))})
            out = {"ok": True, "feitas": feitas, "repetidas": []}
        elif a == "retorno":
            feitos = []
            for x in req["retornos"]:
                l = linhas[x["row"]-4]; l[9] = x["hr"]; l[10] = x["pax"]; feitos.append({"row": x["row"], "n": l[0]})
            out = {"ok": True, "feitos": feitos}
        elif a == "rascunho_ler": out = {"ok": True, "rascunho": srv["rasc"].get(aba)}
        elif a == "rascunho_salvar": srv["rasc"][aba] = req["rascunho"]; out = {"ok": True}
        else: out = {"ok": False, "erro": "?"}
        await route.fulfill(json=out)

    pg = await b.new_page(viewport={"width": 390, "height": 844})
    pg.on("pageerror", lambda e: falhas.append("erro JS: %s" % e))
    await pg.add_init_script("window.CS_API_URL='https://api.teste/exec';localStorage.setItem('cs-day','05/12')")
    await pg.route("**/fonts.googleapis.com/**", lambda r: r.abort())
    await pg.route("https://api.teste/**", api)
    await pg.goto(PAGE); await pg.wait_for_timeout(500)
    confere(await pg.is_visible("#lock"), "abre na tela de login")
    confere(not await pg.is_visible("#fBus"), "nada da planilha aparece antes do login")
    confere(srv["pedidos"] == 0, "não consulta a planilha antes do login")
    await pg.fill("#pin", "errada"); await pg.click("#fPin .go"); await pg.wait_for_timeout(500)
    confere(await pg.is_visible("#lock") and "incorreta" in (await pg.text_content("#msgP")), "senha errada não entra e avisa")
    confere(await pg.evaluate("localStorage.getItem('cs-pin')") is None, "senha errada não fica salva")
    await pg.fill("#pin", "Senha_Teste1"); await pg.click("#fPin .go"); await pg.wait_for_timeout(600)
    confere(not await pg.is_visible("#lock") and await pg.is_visible("#fBus"), "senha certa entra")
    confere(await pg.is_visible("#sair"), "mostra o botão Sair")
    await pg.click("#origs button[data-o=PI]"); await pg.wait_for_timeout(400)
    await pg.click("#days button[data-d='05/12']"); await pg.wait_for_timeout(500)
    # dois ônibus de uma vez
    await pg.fill(".ent:nth-child(1) [data-k=pref]", "11111"); await pg.fill(".ent:nth-child(1) [data-k=mot]", "Zé"); await pg.fill(".ent:nth-child(1) [data-k=guia]", "Ana")
    await pg.click("#addE")
    await pg.fill(".ent:nth-child(2) [data-k=pref]", "22222"); await pg.fill(".ent:nth-child(2) [data-k=mot]", "Rui"); await pg.fill(".ent:nth-child(2) [data-k=guia]", "Bia")
    await pg.wait_for_timeout(900)
    confere(srv["rasc"].get("PI 05/12", {}).get("saidas", [{}])[0].get("pref") == "11111", "rascunho salvo no servidor")
    await pg.click("#bSaida"); await pg.wait_for_timeout(800)
    confere([l[1] for l in srv["PI 05/12"]] == ["11111", "22222"], "duas saídas gravadas na aba PI 05/12")
    confere(await pg.text_content("#fBus") == "2", "placar mostra 2 ônibus")
    confere(not srv.get("05/12"), "nada gravado em Interlagos")
    await pg.click("#mRet"); await pg.wait_for_timeout(300)
    await pg.click("tr[data-r='4'] .now"); await pg.fill("tr[data-r='4'] [data-f=pax]", "40")
    await pg.click("#bRet"); await pg.wait_for_timeout(800)
    confere(srv["PI 05/12"][0][10] == "40", "retorno gravado")
    # trocar de localidade zera os números (Vila Matilde não tem dados)
    await pg.click("#origs button[data-o=VM]"); await pg.wait_for_timeout(500)
    confere(await pg.text_content("#fBus") == "0" and await pg.text_content("#fVolta") == "0", "Vila Matilde mostra 0")
    await pg.click("#origs button[data-o=PI]"); await pg.wait_for_timeout(500)
    confere(await pg.text_content("#fBus") == "2", "voltar para Parada Inglesa mostra 2")
    # dados em Interlagos 28/11 para o resumo
    # 12/12-like: 36 ônibus em 45 posições, depois uma linha de soma sem rótulo (como na aba 06/12)
    srv["VM 29/11"] = [[str(k+1), "7%04d" % k, "N", "M", "G", "1", "", "", "19:00", "", "", ""] for k in range(36)] + [[str(k+1)] for k in range(36, 45)] + [["", "", "", "", "", "999", "", "", "", "", "999", ""], ["", "", "", "", "TOTAL:", "999"]]
    srv["28/11"] = [["1","68638","N","A","B","10","","","18:00","20:00","8",""], ["2","","S","","","","","","20:05","","",""], ["","","","","TOTAL:","10","","","","","8"], ["","","","","","","","","","","",""]]
    await pg.click("#origs button[data-o=RES]"); await pg.wait_for_timeout(600)
    confere(not await pg.is_visible("#days") and not await pg.is_visible("#vSaida"), "Resumo esconde dias e lançamento")
    confere(await pg.text_content("#fBus") == "40" and await pg.text_content("#fIda") == "46" and await pg.text_content("#fVolta") == "48", "Resumo lê além de 32 posições e ignora TOTAL e linha de soma")
    txt = await pg.text_content("#resBox")
    confere("Por local" in txt and "Por dia" in txt and "Vila Matilde" in txt, "Resumo tem tabelas por local e por dia")
    await pg.screenshot(path="captura_resumo.png", full_page=True)
    await pg.click("#origs button[data-o=PI]"); await pg.wait_for_timeout(500)
    await pg.screenshot(path="captura_api.png", full_page=True)
    await pg.close()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        await modo_claude(b)
        await modo_api(b)
        await b.close()
    print("\n%d falha(s)" % len(falhas))
    sys.exit(1 if falhas else 0)

asyncio.run(main())
