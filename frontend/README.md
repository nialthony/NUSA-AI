# TOMBOL RT09 frontend

React 19 + CRACO + Tailwind CSS. Package manager: Yarn Classic 1.22
(`packageManager` di `package.json`), dependency terpin di `yarn.lock`.

```bash
cp .env.example .env   # REACT_APP_BACKEND_URL=http://localhost:8000
yarn install --frozen-lockfile
yarn start             # dev server http://localhost:3000
yarn build             # production build ke build/
```

Deploy: lihat `Dockerfile` di folder ini (build + nginx, SPA fallback) dan
`docker-compose.yml` di root repo. `REACT_APP_BACKEND_URL` adalah build-time
variable, perubahan nilainya butuh rebuild.

GitHub Pages: workflow root `.github/workflows/pages.yml` membuild dengan
`PUBLIC_URL=/<nama-repo>` (subpath proyek) dan deploy via GitHub Actions.
Backend tidak jalan di Pages; set repository variable
`REACT_APP_BACKEND_URL` ke backend yang dideploy terpisah, atau situs tampil
statis dengan status "backend belum terhubung".
