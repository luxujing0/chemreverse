/**
 * Which profiles have seen the guided tour in this browser (2026-12-18).
 *
 * Keys are `id:<studentId>`, or `demo` for the three shared demo personas.  Browsers
 * that finished the tour before it became per-profile (flag `chemreverse_tour_done`)
 * count the demo personas as seen, which is where everyone used to start.
 */
export const DEMO_USERNAMES = ['demo_student', 'student_a', 'student_b'];

const KEY = 'chemreverse_tour_seen';
const LEGACY_KEY = 'chemreverse_tour_done';

function read(): string[] {
  try {
    const raw = localStorage.getItem(KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    const list = Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === 'string') : [];
    if (localStorage.getItem(LEGACY_KEY) === '1' && !list.includes('demo')) list.push('demo');
    return list;
  } catch {
    return [];
  }
}

export function tourSeen(key: string): boolean {
  try {
    localStorage.getItem(KEY);
  } catch {
    return true; // storage blocked: do not nag on every load
  }
  return read().includes(key);
}

export function markTourSeen(key: string): void {
  try {
    const list = read();
    if (!list.includes(key)) list.push(key);
    localStorage.setItem(KEY, JSON.stringify(list.slice(-50)));
  } catch {
    // ignore storage errors
  }
}
