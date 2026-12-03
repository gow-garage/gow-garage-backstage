// SÓ NO "npm run dev": entra logado com o token de DEV gerado por
// ./scripts/gerar-token-dev.sh (grava VITE_TOKEN_DEV em .env.development.local).
// No build de produção este código some (import.meta.env.DEV = false).
if (import.meta.env.DEV && import.meta.env.VITE_TOKEN_DEV) {
  localStorage.setItem('gowgarage.token', import.meta.env.VITE_TOKEN_DEV)
}
