/**
 * Profiles and classes this browser holds the keys for.
 *
 * A protected profile is reachable only with its access token (the recovery code); the
 * server does not list it, so the browser keeps {id, name, token}.  Teacher keys for the
 * classes created or opened here are kept the same way.  Everything lives in
 * localStorage of this browser only.
 */
export interface StoredProfile {
  id: number;
  display_name: string;
  token: string;
}

export interface StoredClass {
  id: number;
  name: string;
  join_code: string;
  teacher_key: string;
}

const PROFILES_KEY = 'chemreverse_my_profiles';
const CLASSES_KEY = 'chemreverse_teacher_classes';

function readList<T>(key: string): T[] {
  try {
    const raw = localStorage.getItem(key);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? (parsed as T[]) : [];
  } catch {
    return [];
  }
}

function writeList<T>(key: string, list: T[]): void {
  try {
    localStorage.setItem(key, JSON.stringify(list));
  } catch {
    // storage full or blocked: the session still works, the key is just not remembered
  }
}

export const profileStore = {
  list: (): StoredProfile[] =>
    readList<StoredProfile>(PROFILES_KEY).filter(
      (p) => p && typeof p.id === 'number' && typeof p.token === 'string'
    ),
  save(p: StoredProfile): void {
    writeList(PROFILES_KEY, [...this.list().filter((x) => x.id !== p.id), p]);
  },
  remove(id: number): void {
    writeList(PROFILES_KEY, this.list().filter((x) => x.id !== id));
  },
  tokenFor(id: number): string | null {
    return this.list().find((x) => x.id === id)?.token ?? null;
  },
};

export const classStore = {
  list: (): StoredClass[] =>
    readList<StoredClass>(CLASSES_KEY).filter(
      (c) => c && typeof c.id === 'number' && typeof c.teacher_key === 'string'
    ),
  save(c: StoredClass): void {
    writeList(CLASSES_KEY, [...this.list().filter((x) => x.id !== c.id), c]);
  },
  remove(id: number): void {
    writeList(CLASSES_KEY, this.list().filter((x) => x.id !== id));
  },
};
