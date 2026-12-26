// Schema pushes are development-only; production migrations require explicit review.
if (process.env.NODE_ENV !== 'development' || process.env.XPEX_ALLOW_DEV_SCHEMA_PUSH !== 'true' || process.env.VERCEL || process.env.RAILWAY_ENVIRONMENT) {
  console.error('Schema push blocked. Use reviewed migrations for deployed databases.');
  process.exitCode = 1;
}
