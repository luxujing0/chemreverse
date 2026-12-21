import { describe, expect, it } from 'vitest';
import { markTourSeen, tourSeen } from './tourStore';

describe('tourStore', () => {
  it('remembers the tour per profile', () => {
    expect(tourSeen('id:7')).toBe(false);
    markTourSeen('id:7');
    expect(tourSeen('id:7')).toBe(true);
    expect(tourSeen('id:8')).toBe(false);
    expect(tourSeen('demo')).toBe(false);
  });

  it('treats the old browser-wide flag as having seen the demo personas only', () => {
    localStorage.setItem('chemreverse_tour_done', '1');
    expect(tourSeen('demo')).toBe(true);
    expect(tourSeen('id:3')).toBe(false);
  });
});
