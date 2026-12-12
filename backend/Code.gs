/**
 * Natal Iluminado · backend (Google Apps Script)
 *
 * Fica ligado à planilha CONTROLE SAIDA – Natal Iluminado
 * (Extensões > Apps Script) e é publicado como "App da Web".
 * A página (GitHub Pages / clipboard.app.br) chama este endereço com POST.
 *
 * Acesso: a página pede a senha da equipe. Aqui fica só o hash SHA-256 dela (o texto da senha
 * não aparece no código). Para trocar a senha, troque HASH_SENHA pelo hash da nova.
 *
 * Veja backend/IMPLANTAR.md.
 */

var DIAS = ["28/11", "29/11", "05/12", "06/12", "12/12", "13/12", "19/12", "20/12"];
var ORIGENS = { INT: "", PI: "PI ", VM: "VM " }; // prefixo do nome da aba
var PRIMEIRA = 4, ULTIMA = 93;                   // até 90 posições (Nº 1 a 90)
var HASH_SENHA = "b87045b2dbd15b1957971eaba48623d4b8e250203e02716bdb4e1e59f3c63911";
var PLANILHA_ID = "1KEvd8ijOcpaL0L9FOM7SkhurquULVKZr_CmYVl5VXDY";

function planilha_() {
  return SpreadsheetApp.getActiveSpreadsheet() || SpreadsheetApp.openById(PLANILHA_ID);
}

function doGet() {
  return json_({ ok: true, servico: "natal-iluminado", hora: new Date().toISOString() });
}

function doPost(e) {
  var req;
  try { req = JSON.parse(e.postData.contents); } catch (err) { return json_({ ok: false, erro: "Pedido inválido." }); }

  if (!senhaOk_(req.pin)) return json_({ ok: false, codigo: "pin", erro: "Senha incorreta." });
  if (req.acao === "entrar") return json_({ ok: true });
  if (req.acao === "resumo") {
    try { return json_({ ok: true, abas: resumo_() }); } catch (err) { return json_({ ok: false, erro: String(err && err.message || err) }); }
  }

  if (!(req.origem in ORIGENS)) return json_({ ok: false, erro: "Origem desconhecida." });
  if (DIAS.indexOf(req.dia) < 0) return json_({ ok: false, erro: "Dia fora da operação." });

  try {
    switch (req.acao) {
      case "ler":              return json_({ ok: true, linhas: ler_(req) });
      case "saida":            return json_(comTrava_(function () { return saida_(req); }));
      case "retorno":          return json_(comTrava_(function () { return retorno_(req); }));
      case "rascunho_ler":     return json_({ ok: true, rascunho: rascunhoLer_(req) });
      case "rascunho_salvar":  return json_(comTrava_(function () { return rascunhoSalvar_(req); }));
      default:                 return json_({ ok: false, erro: "Ação desconhecida." });
    }
  } catch (err) {
    return json_({ ok: false, erro: String(err && err.message || err) });
  }
}

/* ---------- planilha ---------- */

function aba_(req) {
  var nome = ORIGENS[req.origem] + req.dia;
  var sh = planilha_().getSheetByName(nome);
  if (!sh) throw new Error("Dados deste local e dia não encontrados.");
  return sh;
}

// Todas as abas (origem × dia) de uma vez, para o resumo da operação.
function resumo_() {
  var ss = planilha_(), out = {};
  for (var o in ORIGENS) {
    for (var i = 0; i < DIAS.length; i++) {
      var nome = ORIGENS[o] + DIAS[i], sh = ss.getSheetByName(nome);
      out[o + "|" + DIAS[i]] = sh ? linhas_(sh) : null;
    }
  }
  return out;
}

// Posições de ônibus de uma aba: linhas seguidas com número na coluna Nº, a partir da linha 4.
// Para na primeira linha sem número (TOTAL, linha de soma ou fim), até 90 posições.
function linhas_(sh) {
  var n = Math.min(ULTIMA, sh.getMaxRows()) - PRIMEIRA + 1;
  if (n < 1) return [];
  var v = sh.getRange(PRIMEIRA, 1, n, 12).getDisplayValues();
  for (var i = 0; i < v.length; i++) {
    if (!/^\d+$/.test(txt_(v[i][0]))) return v.slice(0, i);
  }
  return v;
}

function ler_(req) {
  return linhas_(aba_(req));
}

function senhaOk_(s) {
  var d = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, String(s || ""), Utilities.Charset.UTF_8);
  var hex = d.map(function (b) { return ("0" + (b & 255).toString(16)).slice(-2); }).join("");
  return hex === HASH_SENHA;
}

function vazio_(v) { var s = String(v == null ? "" : v).trim(); return s === "" || s === "-"; }
function usada_(r) { return !vazio_(r[1]) || !vazio_(r[3]) || !vazio_(r[4]) || !vazio_(r[5]) || !vazio_(r[8]); }
function num_(v) { var n = parseInt(String(v == null ? "" : v).replace(/\D/g, ""), 10); return isNaN(n) ? 0 : n; }
function hora_(v) { var m = /(\d{1,2}):(\d{2})/.exec(String(v == null ? "" : v)); return m ? ("0" + m[1]).slice(-2) + ":" + m[2] : ""; }
function txt_(v, max) { return String(v == null ? "" : v).trim().slice(0, max || 80); }

function saida_(req) {
  var sh = aba_(req);
  var linhas = linhas_(sh);
  var lista = Array.isArray(req.saidas) ? req.saidas : [];
  if (!lista.length) return { ok: false, erro: "Nenhuma saída enviada." };

  for (var i = 0; i < lista.length; i++) {
    var x = lista[i];
    if (!/^\d{5}$/.test(txt_(x.pref))) return { ok: false, erro: "Ônibus " + (i + 1) + ": o prefixo precisa ter 5 dígitos." };
    if (vazio_(x.mot) || vazio_(x.guia)) return { ok: false, erro: "Ônibus " + (i + 1) + ": preencha motorista e guia." };
    if (!/^\d{1,2}:\d{2}$/.test(txt_(x.hora))) return { ok: false, erro: "Ônibus " + (i + 1) + ": hora da saída inválida." };
  }

  var feitas = [], repetidas = [];
  for (var j = 0; j < lista.length; j++) {
    var e = lista[j];
    // Mesmo prefixo com a mesma hora já está na aba: é reenvio, não grava de novo.
    var ja = -1;
    for (var k = 0; k < linhas.length; k++) {
      if (txt_(linhas[k][1]) === txt_(e.pref) && hora_(linhas[k][8]) === hora_(e.hora)) { ja = k; break; }
    }
    if (ja >= 0) { repetidas.push({ id: e.id, n: linhas[ja][0] || String(ja + 1) }); continue; }

    var livre = -1;
    for (var m = 0; m < linhas.length; m++) if (!usada_(linhas[m])) { livre = m; break; }
    if (livre < 0) return { ok: false, feitas: feitas, repetidas: repetidas, erro: "Não há mais posições livres neste dia." };

    var valores = [+txt_(e.pref), e.art === "S" ? "S" : "N", txt_(e.mot), txt_(e.guia),
      num_(e.pax), num_(e.pe), num_(e.pcd), txt_(e.hora, 5), "", "", txt_(e.obs, 200)];
    sh.getRange(PRIMEIRA + livre, 2, 1, 11).setValues([valores]);
    linhas[livre] = [linhas[livre][0]].concat(valores.map(String));
    feitas.push({ id: e.id, n: linhas[livre][0] || String(livre + 1) });
  }
  SpreadsheetApp.flush();
  return { ok: true, feitas: feitas, repetidas: repetidas };
}

function retorno_(req) {
  var sh = aba_(req);
  var linhas = linhas_(sh);
  var lista = Array.isArray(req.retornos) ? req.retornos : [];
  var feitos = [], ignorados = [];
  for (var i = 0; i < lista.length; i++) {
    var r = lista[i], row = parseInt(r.row, 10), idx = row - PRIMEIRA;
    if (!(idx >= 0 && idx < linhas.length) || !usada_(linhas[idx])) { ignorados.push(row); continue; }
    if (!vazio_(linhas[idx][9])) { ignorados.push(row); continue; } // retorno já gravado
    if (!/^\d{1,2}:\d{2}$/.test(txt_(r.hr))) return { ok: false, feitos: feitos, erro: "Hora de retorno inválida no ônibus Nº " + linhas[idx][0] + "." };
    sh.getRange(row, 10, 1, 2).setValues([[txt_(r.hr, 5), num_(r.pax)]]);
    feitos.push({ row: row, n: linhas[idx][0] });
  }
  SpreadsheetApp.flush();
  return { ok: true, feitos: feitos, ignorados: ignorados };
}

/* ---------- rascunho compartilhado ---------- */

function chave_(req) { return "rascunho:" + req.origem + ":" + req.dia; }

function rascunhoLer_(req) {
  var v = PropertiesService.getScriptProperties().getProperty(chave_(req));
  return v ? JSON.parse(v) : null;
}

function rascunhoSalvar_(req) {
  var r = req.rascunho || {};
  var corpo = JSON.stringify({ saidas: Array.isArray(r.saidas) ? r.saidas.slice(0, 90) : [], ret: r.ret && typeof r.ret === "object" ? r.ret : {}, at: Date.now() });
  if (corpo.length > 9000) return { ok: false, erro: "Rascunho grande demais." };
  PropertiesService.getScriptProperties().setProperty(chave_(req), corpo);
  return { ok: true };
}

/* ---------- utilidades ---------- */

function comTrava_(fn) {
  var trava = LockService.getScriptLock();
  if (!trava.tryLock(20000)) return { ok: false, erro: "Sistema ocupado, tente de novo em alguns segundos." };
  try { return fn(); } finally { trava.releaseLock(); }
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
