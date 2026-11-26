import { useMe } from "./use-me";

/**
 * Whether the signed-in user has a permission code, e.g. "COURSE_WRITE".
 * Only for showing or hiding UI; the backend checks every request itself.
 */
export function useHasPermission(code: string): boolean {
  const { data } = useMe();
  return !!data?.permissions.includes(code);
}
