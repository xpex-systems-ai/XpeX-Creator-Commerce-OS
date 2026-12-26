import test from 'node:test';
import assert from 'node:assert/strict';
import { isAuthorized,pathAllowed } from './xpex-preview-gate.mjs';
import { isXpeXDemoAllowed } from '../apps/frontend/src/app/xpex-commerce/lib/access-policy.ts';
const password='synthetic-password-32-chars-minimum';
const header=(value)=>'Basic '+Buffer.from(value).toString('base64');
test('requires correct strong credential',()=>{assert.equal(isAuthorized(undefined,'xpex-preview',password),false);assert.equal(isAuthorized(header('xpex-preview:wrong'),'xpex-preview',password),false);assert.equal(isAuthorized(header('xpex-preview:'+password),'xpex-preview',password),true);assert.equal(isAuthorized(header('xpex-preview:short'),'xpex-preview','short'),false);});
test('restricts preview paths',()=>{ for(const p of ['/api/xpex-commerce/diagnostics','/analytics','/auth/login','//evil.site/xpex-commerce','/xpex-commerce/%2e%2e/api','/xpex-commerce/%5capi'])assert.equal(pathAllowed(p),false,p);for(const p of ['/xpex-commerce','/xpex-commerce/calendar','/_next/static/test.js'])assert.equal(pathAllowed(p),true,p);});
test('Render remains closed unless protected wrapper opts in and backend disabled',()=>{let e={RENDER:'true',XPEX_COMMERCE_PUBLIC_PREVIEW_ENABLED:'true',NEXT_PUBLIC_XPEX_COMMERCE_BACKEND_ENABLED:'false'};assert.equal(isXpeXDemoAllowed(e),false);assert.equal(isXpeXDemoAllowed({...e,XPEX_RENDER_PROTECTED_PREVIEW:'true'}),true);assert.equal(isXpeXDemoAllowed({...e,XPEX_RENDER_PROTECTED_PREVIEW:'true',NEXT_PUBLIC_XPEX_COMMERCE_BACKEND_ENABLED:'true'}),false);assert.equal(isXpeXDemoAllowed({...e,XPEX_RENDER_PROTECTED_PREVIEW:'true',XPEX_COMMERCE_REQUIRE_AUTH:'true'}),false);});
