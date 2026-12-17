import { describe, expect, it } from 'vitest';
import { classStore, profileStore } from './profileStore';

describe('profileStore', () => {
  it('saves, replaces and removes profiles by id', () => {
    profileStore.save({ id: 7, display_name: '甲', token: 'CR-AAAA-BBBB-CCCC-DDDD' });
    profileStore.save({ id: 8, display_name: '乙', token: 'CR-EEEE-FFFF-GGGG-HHHH' });
    profileStore.save({ id: 7, display_name: '甲2', token: 'CR-ZZZZ-BBBB-CCCC-DDDD' });
    expect(profileStore.list().map((p) => p.display_name).sort()).toEqual(['乙', '甲2']);
    expect(profileStore.tokenFor(7)).toBe('CR-ZZZZ-BBBB-CCCC-DDDD');
    profileStore.remove(7);
    expect(profileStore.tokenFor(7)).toBeNull();
  });

  it('survives corrupted storage', () => {
    localStorage.setItem('chemreverse_my_profiles', '{not json');
    expect(profileStore.list()).toEqual([]);
    localStorage.setItem('chemreverse_my_profiles', JSON.stringify([{ id: 'x' }, { id: 3, token: 'CR-1' }]));
    expect(profileStore.list()).toEqual([{ id: 3, token: 'CR-1' }]);
  });

  it('keeps teacher classes separately', () => {
    classStore.save({ id: 1, name: '一班', join_code: 'ABCDEF', teacher_key: 'T-x' });
    expect(classStore.list()).toHaveLength(1);
    expect(profileStore.list()).toHaveLength(0);
  });
});
