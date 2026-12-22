// Keep the Playwright pair independent of the developer's web and API ports.
export const webPort = 3100;
export const apiPort = 8100;
export const webOrigin = `http://localhost:${webPort}`;
export const apiBase = `http://127.0.0.1:${apiPort}/api/v1`;
export const health = `${apiBase}/health`;
