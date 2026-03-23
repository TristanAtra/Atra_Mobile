const isDev = import.meta.env.DEV;
export const logger = {
  log: (...args: unknown[]) => isDev && console.log(...args),
  debug: (...args: unknown[]) => isDev && console.debug(...args),
  info: (...args: unknown[]) => isDev && console.info(...args),
  warn: (...args: unknown[]) => isDev && console.warn(...args),
};
