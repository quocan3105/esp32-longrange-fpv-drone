#!/usr/bin/env node
/**
 * TabCAD Cloud Server Emulator (mirrors quocan3105/tabcad lib/server.dart LocalServer).
 * Serves the authentic TabCAD web core (assets/web: WebGL2 + three.js + KiCad 6-10 engine)
 * on 127.0.0.1 and exposes /api/{list,read,write,mkdir,exists,device} scoped strictly to
 * this repository's hardware/ directory (NEVER touching any user local resources).
 */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const TABCAD_WEB_DIR = process.env.TABCAD_WEB_DIR || '/home/antigravity/tabcad/assets/web';
const WORKSPACE_ROOT = path.resolve(process.env.TABCAD_ROOT || path.join(process.cwd(), 'hardware'));
const PORT = parseInt(process.env.TABCAD_PORT || '47321', 10);
const TOKEN = process.env.TABCAD_TOKEN || crypto.randomBytes(16).toString('hex');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.wasm': 'application/wasm',
  '.woff2': 'font/woff2',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.md': 'text/markdown; charset=utf-8',
  '.sh': 'text/x-shellscript; charset=utf-8',
};

function safePath(raw) {
  if (!raw) throw new Error('Missing path');
  const norm = path.resolve(raw);
  if (norm !== WORKSPACE_ROOT && !norm.startsWith(WORKSPACE_ROOT + path.sep)) {
    throw new Error(`Access denied outside hardware root: ${norm}`);
  }
  return norm;
}

function walkDir(dir, root, depth, out) {
  if (out.length > 8000) return;
  let items = [];
  try {
    items = fs.readdirSync(dir, { withFileTypes: true });
  } catch {
    return;
  }
  for (const e of items) {
    if (e.name.startsWith('.') || e.name.endsWith('.tabcad-tmp')) continue;
    const full = path.join(dir, e.name);
    const rel = path.relative(root, full).replace(/\\/g, '/');
    if (e.isDirectory()) {
      out.push({ p: rel, d: true });
      if (depth > 1) walkDir(full, root, depth - 1, out);
    } else if (e.isFile()) {
      const st = fs.statSync(full);
      out.push({ p: rel, d: false, s: st.size, m: Math.floor(st.mtimeMs) });
    }
  }
}

const server = http.createServer((req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  const u = new URL(req.url, `http://127.0.0.1:${PORT}`);
  const pth = decodeURIComponent(u.pathname);

  try {
    if (pth.startsWith('/api/')) {
      if (req.headers['x-tabcad-token'] !== TOKEN) {
        res.statusCode = 403;
        res.end('Forbidden');
        return;
      }
      const op = pth.slice(5);
      if (op === 'list') {
        const dir = safePath(u.searchParams.get('path'));
        const depth = parseInt(u.searchParams.get('depth') || '3', 10);
        const out = [];
        walkDir(dir, dir, depth, out);
        res.setHeader('Content-Type', 'application/json');
        res.end(JSON.stringify(out));
        return;
      }
      if (op === 'read') {
        const f = safePath(u.searchParams.get('path'));
        if (!fs.existsSync(f)) {
          res.statusCode = 404;
          res.end(`Not found: ${f}`);
          return;
        }
        res.setHeader('Content-Type', 'application/octet-stream');
        fs.createReadStream(f).pipe(res);
        return;
      }
      if (op === 'write') {
        const target = safePath(u.searchParams.get('path'));
        const chunks = [];
        req.on('data', (c) => chunks.push(c));
        req.on('end', () => {
          const buf = Buffer.concat(chunks);
          fs.mkdirSync(path.dirname(target), { recursive: true });
          fs.writeFileSync(target, buf);
          res.setHeader('Content-Type', 'application/json');
          res.end(JSON.stringify({ ok: true, bytes: buf.length }));
        });
        return;
      }
      if (op === 'mkdir') {
        fs.mkdirSync(safePath(u.searchParams.get('path')), { recursive: true });
        res.setHeader('Content-Type', 'application/json');
        res.end(JSON.stringify({ ok: true }));
        return;
      }
      if (op === 'exists') {
        const target = safePath(u.searchParams.get('path'));
        res.setHeader('Content-Type', 'application/json');
        res.end(JSON.stringify({ exists: fs.existsSync(target) }));
        return;
      }
      if (op === 'device') {
        res.setHeader('Content-Type', 'application/json');
        res.end(JSON.stringify({ model: 'TabCAD-Cloud-Server-Emulator', platform: 'linux-headless' }));
        return;
      }
      res.statusCode = 404;
      res.end('Unknown API op');
      return;
    }

    const rel = pth === '/' ? '/index.html' : pth;
    if (rel.includes('..')) {
      res.statusCode = 404;
      res.end('Not found');
      return;
    }
    const assetFile = path.join(TABCAD_WEB_DIR, rel);
    if (!assetFile.startsWith(TABCAD_WEB_DIR) || !fs.existsSync(assetFile) || !fs.statSync(assetFile).isFile()) {
      res.statusCode = 404;
      res.end('Not found');
      return;
    }
    res.setHeader('Content-Type', MIME[path.extname(assetFile).toLowerCase()] || 'application/octet-stream');
    fs.createReadStream(assetFile).pipe(res);
  } catch (err) {
    res.statusCode = 500;
    res.setHeader('Content-Type', 'text/plain; charset=utf-8');
    res.end(String(err));
  }
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(JSON.stringify({
    status: 'TABCAD_EMULATOR_READY',
    url: `http://127.0.0.1:${PORT}`,
    token: TOKEN,
    root: WORKSPACE_ROOT,
    webDir: TABCAD_WEB_DIR,
  }));
});
