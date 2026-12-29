/* StokBriK — service worker (modo hospedado). Guarda SÓ o "casco" (página, manifest, ícones e logos) para o app abrir;
   dados nunca passam por aqui: /api/ não é interceptado. Rede primeiro: o cache só serve quando não há conexão.
   __CASCO__ é trocado pelo servidor a cada versão, o que faz o app instalado se atualizar sozinho. */
const CACHE = 'stokbrik-casco-__CASCO__';
const CASCO = ['./', 'manifest.webmanifest', 'logo.png', 'sbk.png', 'logo-escuro.png', 'sbk-escuro.png',
  'icons/favicon.svg', 'icons/favicon-32.png', 'icons/apple-touch-icon.png', 'icons/icon-192.png', 'icons/icon-512.png'];
/* nunca guardar erro nem redirecionamento (a tela de login do Access não pode virar "o app") */
const guardavel = r => r.ok && !r.redirected && r.type === 'basic';

self.addEventListener('install', e => e.waitUntil((async () => {
  const c = await caches.open(CACHE);
  await Promise.all(CASCO.map(async u => { try { const r = await fetch(u, { cache: 'reload' }); if (guardavel(r)) await c.put(u, r); } catch (x) {} }));
  await self.skipWaiting();
})()));

self.addEventListener('activate', e => e.waitUntil((async () => {
  await Promise.all((await caches.keys()).filter(k => k !== CACHE).map(k => caches.delete(k)));
  await self.clients.claim();
})()));

self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin || url.pathname.startsWith('/api/')) return;
  const pagina = req.mode === 'navigate' && (url.pathname === '/' || url.pathname === '/index.html');
  const chave = pagina ? './' : url.pathname.slice(1);
  if (!pagina && !CASCO.includes(chave)) return;
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    try {
      const r = await fetch(req);
      if (guardavel(r)) await c.put(chave, r.clone());
      return r;
    } catch (x) {
      const guardado = await c.match(chave);
      if (guardado) return guardado;
      throw x;
    }
  })());
});
