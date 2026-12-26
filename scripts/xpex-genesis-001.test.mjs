import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { isXpeXDemoAllowed, verifyXpeXSession } from '../apps/frontend/src/app/xpex-commerce/lib/access-policy.ts';
const policy = { VERCEL: '1', VERCEL_ENV: 'preview', XPEX_COMMERCE_PUBLIC_PREVIEW_ENABLED: 'true', NEXT_PUBLIC_XPEX_COMMERCE_BACKEND_ENABLED: 'false' };
for (const [name, env, expected] of [
  ['empty denies', {}, false], ['authorized preview demo', policy, true], ['production denies', {...policy, VERCEL_ENV:'production'}, false], ['unknown deploy denies', {...policy, VERCEL_ENV:undefined}, false], ['missing opt-in denies', {...policy, XPEX_COMMERCE_PUBLIC_PREVIEW_ENABLED:undefined}, false], ['backend enabled denies', {...policy, NEXT_PUBLIC_XPEX_COMMERCE_BACKEND_ENABLED:'true'}, false], ['auth override denies', {...policy, XPEX_COMMERCE_REQUIRE_AUTH:'true'}, false], ['local explicit demo', {NODE_ENV:'development', XPEX_COMMERCE_PUBLIC_PREVIEW_ENABLED:'true'}, true], ['local default denies', {NODE_ENV:'development'}, false], ['public client flag insufficient', {VERCEL_ENV:'preview', NEXT_PUBLIC_XPEX_COMMERCE_PUBLIC_PREVIEW_ENABLED:'true'}, false],
]) test(name, () => assert.equal(isXpeXDemoAllowed(env), expected));
const scripts = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')).scripts;
test('startup does not push or reset database', () => { assert.doesNotMatch(scripts['pm2-run'], /prisma|delete all/); assert.doesNotMatch(scripts['prisma-db-push'], /accept-data-loss|force-reset/); });
test('schema push guard rejects deployment and default', () => { for (const env of [{}, {NODE_ENV:'production', XPEX_ALLOW_DEV_SCHEMA_PUSH:'true'}, {NODE_ENV:'development', XPEX_ALLOW_DEV_SCHEMA_PUSH:'true', VERCEL:'1'}, {NODE_ENV:'development', XPEX_ALLOW_DEV_SCHEMA_PUSH:'true', RAILWAY_ENVIRONMENT:'production'}]) assert.equal(spawnSync(process.execPath, ['scripts/xpex-db-push-guard.mjs'], {env}).status,1); });
test('reset disabled', () => assert.equal(spawnSync(process.execPath, ['scripts/xpex-block-db-reset.mjs']).status,1));

test('no cookie or missing backend never makes a request', async () => {
  const fail = async () => { throw new Error('unexpected request'); };
  assert.equal(await verifyXpeXSession(undefined,'fake',undefined,fail),false);
  assert.equal(await verifyXpeXSession('https://backend.example',undefined,undefined,fail),false);
});
test('session validates identity and organization, refuses redirect and caching', async () => {
  const fetcher = async (url, options) => {
    assert.equal(url,'https://backend.example/api/user/self');
    assert.equal(options.headers.auth,'test-only');
    assert.equal(options.redirect,'error');
    assert.equal(options.cache,'no-store');
    return Response.json({id:'user-test',orgId:'org-test'});
  };
  assert.equal(await verifyXpeXSession('https://backend.example/api','test-only',undefined,fetcher),true);
});
test('rejected session, invalid payload, network error all deny', async () => {
  for (const response of [new Response('',{status:401}),Response.json({id:'test'}),Response.json([])]) {
    assert.equal(await verifyXpeXSession('https://backend.example','fake',undefined,async()=>response),false);
  }
  assert.equal(await verifyXpeXSession('https://backend.example','fake',undefined,async()=>{throw new Error('offline')}),false);
});
