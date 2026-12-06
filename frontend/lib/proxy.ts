/** Build the backend URL for the same-origin BFF route. */

export function proxyTarget(
  backendUrl: string,
  path: string[],
  search: string = "",
): string {
  const base = (backendUrl || "http://127.0.0.1:8000").replace(/\/$/, "");
  const tail = path.map((segment) => encodeURIComponent(segment)).join("/");
  return `${base}/api/${tail}${search}`;
}

export const FORWARDED_HEADER_BLOCKLIST = new Set([
  "host",
  "connection",
  "content-length",
  "transfer-encoding",
]);
