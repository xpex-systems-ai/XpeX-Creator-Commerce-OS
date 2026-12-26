import { createHash, timingSafeEqual } from 'node:crypto';
const digest = (value) => createHash('sha256').update(value).digest();
export function isAuthorized(header, user, password) {
  if (typeof header !== 'string' || !header.startsWith('Basic ') || !user || typeof password !== 'string' || password.length < 32 || header.length > 1024) return false;
  try { return timingSafeEqual(digest(Buffer.from(header.slice(6), 'base64').toString('utf8')), digest(user + ':' + password)); }
  catch { return false; }
}
export function pathAllowed(raw) {
  try {
    if (typeof raw !== 'string' || !raw.startsWith('/') || raw.startsWith('//')) return false;
    const path = decodeURIComponent(new URL(raw,'http://localhost').pathname);
    if (path.includes('\\') || path.includes('..') || path.includes('%')) return false;
    return path === '/xpex-commerce' || path.startsWith('/xpex-commerce/') || path.startsWith('/_next/static/') ||
      path.startsWith('/icons/') || path.startsWith('/images/') || path.startsWith('/fonts/') ||
      path === '/favicon.ico' || path === '/favicon.png' || path === '/logo.svg';
  } catch { return false; }
}
