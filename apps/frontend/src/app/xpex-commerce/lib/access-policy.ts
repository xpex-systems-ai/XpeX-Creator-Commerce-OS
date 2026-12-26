/** Server-side preview policy. No credentials or user data are accepted here. */
export function isXpeXDemoAllowed(env: Record<string, string | undefined>): boolean {
  const flag = (value?: string) => value?.trim().toLowerCase() === 'true';
  return (env.VERCEL_ENV === 'preview' || (env.RENDER === 'true' && env.XPEX_RENDER_PROTECTED_PREVIEW === 'true') || (!env.VERCEL && !env.RENDER && env.NODE_ENV === 'development')) &&
    flag(env.XPEX_COMMERCE_PUBLIC_PREVIEW_ENABLED) &&
    !flag(env.XPEX_COMMERCE_REQUIRE_AUTH) &&
    !flag(env.NEXT_PUBLIC_XPEX_COMMERCE_BACKEND_ENABLED);
}

/** Verify a server-trusted backend response without forwarding credentials to redirects. */
export async function verifyXpeXSession(
  baseUrl: string | undefined, session: string | undefined, organization?: string,
  fetcher: typeof fetch = fetch
): Promise<boolean> {
  if (!baseUrl || !session) return false;
  try {
    const url = new URL(baseUrl);
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.search || url.hash) return false;
    const response = await fetcher(baseUrl.replace(/\/+$/, '') + '/user/self', {
      method: 'GET', cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(5000),
      headers: { Accept: 'application/json', auth: session, ...(organization ? { showorg: organization } : {}) },
    });
    if (!response.ok) return false;
    const identity = await response.json();
    return typeof identity?.id === 'string' && !!identity.id &&
      typeof identity?.orgId === 'string' && !!identity.orgId;
  } catch { return false; }
}
