(function () {
    var theme = null;
    try { theme = localStorage.getItem('nm-theme'); } catch (e) { /* xususiy oyna */ }
    if (theme !== 'dark' && theme !== 'light') {
        theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }
    document.documentElement.setAttribute('data-bs-theme', theme);
})();
