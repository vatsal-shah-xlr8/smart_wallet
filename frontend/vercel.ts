const apiOrigin = process.env.WALLET_API_ORIGIN;

if (!apiOrigin) {
  throw new Error('Set WALLET_API_ORIGIN to the deployed FastAPI origin.');
}

const apiUrl = new URL(apiOrigin);
if (apiUrl.protocol !== 'https:' || (apiOrigin !== apiUrl.origin && apiOrigin !== `${apiUrl.origin}/`)) {
  throw new Error('WALLET_API_ORIGIN must be an HTTPS origin with no path.');
}

export const config = {
  framework: 'vite',
  rewrites: [
    {
      source: '/api/:path*',
      destination: `${apiUrl.origin}/api/:path*`,
    },
  ],
};
