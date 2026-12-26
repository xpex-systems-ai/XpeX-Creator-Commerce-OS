import { ReactNode } from 'react';
import clsx from 'clsx';
import { cookies } from 'next/headers';
import { notFound, redirect } from 'next/navigation';
import { isXpeXDemoAllowed, verifyXpeXSession } from './lib/access-policy';
import { xpexFontClassName } from '@gitroom/frontend/app/xpex-brand-tokens';
import '../global.scss';

export default async function XpeXCommerceLayout({ children }: { children: ReactNode }) {
  if (!isXpeXDemoAllowed(process.env)) {
    const cookieStore = await cookies();
    const session = cookieStore.get('auth')?.value;
    if (!session) redirect('/auth/login');
    if (!await verifyXpeXSession(process.env.BACKEND_INTERNAL_URL, session, cookieStore.get('showorg')?.value)) notFound();
  }
  return (
    <html lang="pt-BR">
      <body className={clsx(xpexFontClassName, 'dark')}>{children}</body>
    </html>
  );
}
