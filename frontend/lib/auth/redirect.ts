/**
 * Where to go after login. Only same-site paths are accepted, so a crafted
 * link like /login?next=https://evil.example can't send users elsewhere.
 */
export function safeNextPath(next: string | null | undefined): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) {
    return "/";
  }
  return next;
}
