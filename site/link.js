// Compartilhar: no celular abre o menu do sistema; no computador copia o link.
document.querySelectorAll('[data-link]').forEach(b => {
  const texto = b.textContent;
  b.addEventListener('click', async () => {
    const url = new URL(b.dataset.link || location.pathname, location.href).href;
    if (navigator.share && matchMedia('(pointer: coarse)').matches) {
      try { await navigator.share({ title: b.dataset.titulo || document.title, url }); } catch {}
      return;
    }
    try { await navigator.clipboard.writeText(url); b.textContent = 'Link copiado'; }
    catch { prompt('Copie o link:', url); }
    setTimeout(() => b.textContent = texto, 2000);
  });
});
