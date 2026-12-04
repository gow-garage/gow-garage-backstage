// crypto.randomUUID só existe em contexto seguro (HTTPS ou localhost). No acesso
// interno por HTTP (backstage.172.17.1.45.nip.io) o Backstage quebra sem ela.
// Implementação RFC 4122 v4 sobre crypto.getRandomValues (disponível também em HTTP).
// Pode sair quando o acesso for só por https://academy-backstage.gowsolucoes.dev.
(function () {
  var c = globalThis.crypto;
  if (!c || typeof c.randomUUID === 'function' || typeof c.getRandomValues !== 'function') return;
  c.randomUUID = function () {
    var b = c.getRandomValues(new Uint8Array(16));
    b[6] = (b[6] & 0x0f) | 0x40;
    b[8] = (b[8] & 0x3f) | 0x80;
    var h = Array.prototype.map.call(b, function (x) { return (x + 0x100).toString(16).slice(1); }).join('');
    return h.slice(0, 8) + '-' + h.slice(8, 12) + '-' + h.slice(12, 16) + '-' + h.slice(16, 20) + '-' + h.slice(20);
  };
})();
