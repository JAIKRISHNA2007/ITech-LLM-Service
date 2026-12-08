import { mkdir, copyFile, writeFile } from 'node:fs/promises';
const raw = process.env.RENDER_API_URL;
if (!raw) throw new Error('Set RENDER_API_URL in Vercel environment variables');
const url = new URL(raw);
if (url.protocol !== 'https:' || url.username || url.password || url.pathname !== '/' || url.search || url.hash) throw new Error('RENDER_API_URL must be an HTTPS origin without a path');
await mkdir('dist', {recursive:true});
for (const file of ['index.html','app.js','style.css']) await copyFile(file, `dist/${file}`);
await writeFile('dist/config.js', `window.RENDER_API_URL = ${JSON.stringify(url.origin)};\n`);
