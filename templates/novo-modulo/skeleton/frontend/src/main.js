import './token-dev.js' // primeiro: token de dev (só no npm run dev)
import { api, usuario } from 'gow-garage-ui'
import './estilo.css'

// Chamadas SEMPRE relativas: api('api/...') vira /${{ values.modulo }}/api/... no cluster
// e /api/... no npm run dev (proxy para a API local). O token vai junto.
const $ = (id) => document.getElementById(id)

const u = usuario()
$('usuario').textContent = u ? `${u.nome} (${u.usuario}) — ${u.role}` : 'não logado'

try {
  const dados = await api('api/exemplo')
  $('tabelas').className = ''
  $('tabelas').innerHTML = `
    <table class="gg-tabela">
      <thead><tr><th>Tabela</th><th class="gg-num">Linhas</th></tr></thead>
      <tbody>${dados.tabelas
        .map((t) => `<tr><td>${t.tabela}</td><td class="gg-num">${t.linhas}</td></tr>`)
        .join('')}</tbody>
    </table>
    <p class="gg-texto-suave">pod: ${dados.pod}</p>`
} catch (erro) {
  $('tabelas').textContent = ''
  $('erro').innerHTML = `<div class="gg-alerta gg-alerta-erro">Erro ao chamar a API: ${erro.message}</div>`
}
